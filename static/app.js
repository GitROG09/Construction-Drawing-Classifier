const input = document.getElementById("file-input");
const dropzone = document.getElementById("dropzone");
const list = document.getElementById("file-list");
const processButton = document.getElementById("process");
const exportButton = document.getElementById("export");
const classifyOption = document.getElementById("classify");
const redactOption = document.getElementById("redact");
const items = [];
let processing = false;

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function refresh() {
  list.replaceChildren();
  document.getElementById("empty-state").hidden = items.length > 0;
  document.getElementById("queue-count").textContent = items.length;
  document.getElementById("selected-count").textContent = items.length
    ? `${items.length} FILE${items.length === 1 ? "" : "S"} SELECTED` : "NO FILES SELECTED";
  document.getElementById("queue-summary").textContent = processing
    ? "PROCESSING DOCUMENTS" : items.length ? "YOUR DOCUMENTS ARE READY TO REVIEW" : "READY WHEN YOU ARE";
  processButton.disabled = processing || !items.length || !(classifyOption.checked || redactOption.checked);
  exportButton.disabled = processing || !items.some(item => item.result);
  input.disabled = processing;
  classifyOption.disabled = processing;
  redactOption.disabled = processing;

  items.forEach((item, index) => {
    const row = element("div", "file-row");
    const fileName = element("div", "file-name");
    fileName.append(element("span", "file-name-icon", "PDF"));
    const fileDetails = element("div");
    const name = element("strong", "", item.file.name);
    name.title = item.file.name;
    fileDetails.append(name, element("small", "", `${(item.file.size / 1024 / 1024).toFixed(2)} MB`));
    fileName.append(fileDetails);
    row.append(fileName);

    const discipline = element("div", "discipline", item.result ? item.result.predicted_class : "—");
    if (item.result) {
      const method = item.result.method;
      const detail = method.startsWith("hard_rule:")
        ? "Rule-based"
        : method === "ml" ? `Model score: ${Math.round(item.result.confidence * 100)}%`
        : `Fallback: ${method.split(":")[0].replace("_", " ")}`;
      discipline.append(element("small", "", detail));
    }
    row.append(discipline);
    const status = element("div");
    status.append(element("span", `badge ${item.statusClass || ""}`, item.status));
    row.append(status);
    const output = element("div");
    if (item.url) {
      const download = element("a", "download-link", "Download PDF ↓");
      download.href = item.url;
      download.download = `${item.file.name.replace(/\.pdf$/i, "")}_redacted.pdf`;
      output.append(download);
    }
    if (!processing) {
      const remove = element("button", "download-link", "Remove ×");
      remove.type = "button";
      remove.setAttribute("aria-label", `Remove ${item.file.name}`);
      remove.addEventListener("click", () => {
        if (item.url) URL.revokeObjectURL(item.url);
        items.splice(index, 1);
        refresh();
      });
      if (item.url) output.append(element("span", "", "  ·  "));
      output.append(remove);
    } else if (!item.url) {
      output.textContent = "—";
    }
    row.append(output);
    if (item.error) row.append(element("div", "row-message", item.error));
    list.append(row);
  });
}

function addFiles(files) {
  if (processing) return;
  for (const file of files) {
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      items.push({file, status: "Invalid file", statusClass: "error", error: "Only PDF files are supported."});
    } else if (file.size > 49 * 1024 * 1024) {
      items.push({file, status: "Too large", statusClass: "error", error: "Choose a PDF smaller than 49 MB."});
    } else {
      items.push({file, status: "Ready"});
    }
  }
  input.value = "";
  refresh();
}

input.addEventListener("change", () => addFiles(input.files));
["dragenter", "dragover"].forEach(eventName => dropzone.addEventListener(eventName, event => {
  event.preventDefault();
  if (!processing) dropzone.classList.add("dragging");
}));
["dragleave", "drop"].forEach(eventName => dropzone.addEventListener(eventName, event => {
  event.preventDefault();
  dropzone.classList.remove("dragging");
}));
dropzone.addEventListener("drop", event => addFiles(event.dataTransfer.files));
[classifyOption, redactOption].forEach(option => option.addEventListener("change", refresh));

async function submit(file, action) {
  const data = new FormData();
  data.append("file", file);
  data.append("action", action);
  const response = await fetch("/api/process", {method: "POST", body: data});
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.error || `Request failed (${response.status}).`);
  }
  return action === "classify" ? response.json() : response.blob();
}

processButton.addEventListener("click", async () => {
  processing = true;
  const classify = classifyOption.checked;
  const redact = redactOption.checked;
  for (const item of items) {
    if (item.url) URL.revokeObjectURL(item.url);
    item.url = null;
    item.result = null;
    item.error = null;
    if (!item.file.name.toLowerCase().endsWith(".pdf") || item.file.size > 49 * 1024 * 1024) {
      item.status = "Skipped";
      item.statusClass = "error";
      item.error = "Only PDFs smaller than 49 MB can be processed.";
      continue;
    }
    item.status = "Processing";
    item.statusClass = "";
    refresh();
    const errors = [];
    if (classify) {
      try {
        item.result = await submit(item.file, "classify");
      } catch (error) {
        errors.push(`Classification: ${error.message}`);
      }
    }
    if (redact) {
      try {
        item.url = URL.createObjectURL(await submit(item.file, "redact"));
      } catch (error) {
        errors.push(`Redaction: ${error.message}`);
      }
    }
    item.status = errors.length ? "Needs attention" : "Complete";
    item.statusClass = errors.length ? "error" : "done";
    item.error = errors.join(" ");
    refresh();
  }
  processing = false;
  refresh();
});

exportButton.addEventListener("click", () => {
  const csvCell = value => {
    let text = String(value);
    if (/^[\s]*[=+\-@]/.test(text)) text = `'${text}`;
    return `"${text.replace(/"/g, '""')}"`;
  };
  const rows = [["filename", "predicted_class", "confidence", "method"]];
  for (const item of items) {
    if (item.result) {
      const result = item.result;
      rows.push([result.filename, result.predicted_class, result.confidence, result.method]);
    }
  }
  const blob = new Blob([rows.map(row => row.map(csvCell).join(",")).join("\r\n")], {type: "text/csv;charset=utf-8"});
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "planroom_predictions.csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

window.addEventListener("beforeunload", () => items.forEach(item => {
  if (item.url) URL.revokeObjectURL(item.url);
}));
refresh();
