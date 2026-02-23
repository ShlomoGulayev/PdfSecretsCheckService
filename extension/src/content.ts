/**
 * Content script – injected into AI chat pages.
 *
 * Observes file-input elements and drag-and-drop events to detect PDF uploads.
 * When a PDF is detected, it reads the file, encodes it as base64, and sends
 * a message to the background service worker for inspection.
 *
 * The upload is NEVER blocked or delayed.
 */

import type { ExtensionMessage } from "./types";

const PDF_MIME = "application/pdf";
const PDF_EXT = ".pdf";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function isPdf(file: File): boolean {
  if (file.type === PDF_MIME) return true;
  if (file.name.toLowerCase().endsWith(PDF_EXT)) return true;
  return false;
}

function fileToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = reader.result as string;
      // Strip the data-URL prefix ("data:...;base64,")
      resolve(result.split(",")[1] ?? result);
    };
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(file);
  });
}

async function handlePdfFile(file: File): Promise<void> {
  console.log(`[PDF Secrets Check] PDF detected: ${file.name} (${file.size} bytes)`);
  try {
    const fileBase64 = await fileToBase64(file);
    const message: ExtensionMessage = {
      type: "PDF_UPLOAD_DETECTED",
      payload: {
        fileName: file.name,
        fileSize: file.size,
        siteOrigin: location.origin,
        fileBase64,
      },
    };
    chrome.runtime.sendMessage(message);
  } catch (err) {
    console.error("[PDF Secrets Check] Failed to read PDF file:", err);
  }
}

function processFileList(files: FileList | File[] | null): void {
  if (!files) return;
  for (const file of Array.from(files)) {
    if (isPdf(file)) {
      handlePdfFile(file);
    }
  }
}

// ---------------------------------------------------------------------------
// 1. Intercept <input type="file"> change events (capture phase)
// ---------------------------------------------------------------------------

document.addEventListener(
  "change",
  (event) => {
    const target = event.target as HTMLInputElement;
    if (target?.tagName === "INPUT" && target.type === "file") {
      processFileList(target.files);
    }
  },
  true // capture phase to fire before the page's own handlers
);

// ---------------------------------------------------------------------------
// 2. Intercept drag-and-drop
// ---------------------------------------------------------------------------

document.addEventListener(
  "drop",
  (event) => {
    const dt = (event as DragEvent).dataTransfer;
    if (dt?.files) {
      processFileList(dt.files);
    }
  },
  true
);

// ---------------------------------------------------------------------------
// 3. Monkey-patch fetch and XMLHttpRequest to catch programmatic uploads
//    that include PDF files in FormData.
// ---------------------------------------------------------------------------

// -- Patch FormData.append to track files added to forms --
const _origAppend = FormData.prototype.append;
const _trackedFiles = new WeakMap<FormData, File[]>();

(FormData.prototype as any).append = function (
  this: FormData,
  name: string,
  value: any,
  fileName?: string,
) {
  if (value instanceof File && isPdf(value)) {
    let tracked = _trackedFiles.get(this);
    if (!tracked) {
      tracked = [];
      _trackedFiles.set(this, tracked);
    }
    tracked.push(value);
    // fire inspection asynchronously – does NOT block
    handlePdfFile(value);
  }
  if (fileName !== undefined) {
    return _origAppend.call(this, name, value as Blob, fileName);
  }
  return _origAppend.call(this, name, value);
};

// ---------------------------------------------------------------------------
// 4. Listen for SHOW_TOAST messages from background to display in-page toast
// ---------------------------------------------------------------------------

chrome.runtime.onMessage.addListener((msg: ExtensionMessage) => {
  if (msg.type === "SHOW_TOAST") {
    showToast(msg.payload);
  }
});

// ---------------------------------------------------------------------------
// In-page toast notification
// ---------------------------------------------------------------------------

function showToast(payload: {
  secretDetected: boolean;
  message: string;
  fileName: string;
  fileSize: number;
  siteOrigin: string;
}): void {
  // Remove existing toast if any
  const existing = document.getElementById("pdf-secrets-toast");
  if (existing) existing.remove();

  const isWarning = payload.secretDetected;

  const toast = document.createElement("div");
  toast.id = "pdf-secrets-toast";
  toast.setAttribute("role", "alert");
  toast.style.cssText = `
    position: fixed;
    top: 20px;
    right: 20px;
    z-index: 2147483647;
    max-width: 420px;
    padding: 16px 20px;
    border-radius: 10px;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    font-size: 14px;
    line-height: 1.5;
    color: #fff;
    background: ${isWarning ? "#d32f2f" : "#388e3c"};
    box-shadow: 0 4px 24px rgba(0,0,0,0.25);
    opacity: 0;
    transform: translateY(-12px);
    transition: opacity 0.3s ease, transform 0.3s ease;
  `;

  const sizeFmt =
    payload.fileSize > 1024 * 1024
      ? `${(payload.fileSize / (1024 * 1024)).toFixed(1)} MB`
      : `${(payload.fileSize / 1024).toFixed(1)} KB`;

  toast.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:start">
      <strong style="font-size:15px">${isWarning ? "⚠️ Secret Detected in PDF" : "✅ PDF Inspection Passed"}</strong>
      <button id="pdf-secrets-toast-close" style="
        background:none;border:none;color:#fff;font-size:18px;cursor:pointer;
        margin:-4px -8px 0 12px;padding:0;line-height:1;
      ">&times;</button>
    </div>
    <div style="margin-top:8px;font-size:13px;opacity:0.95">
      <div><b>File:</b> ${escapeHtml(payload.fileName)} (${sizeFmt})</div>
      <div><b>Site:</b> ${escapeHtml(payload.siteOrigin)}</div>
      ${isWarning ? '<div style="margin-top:6px;padding:6px 8px;background:rgba(0,0,0,0.15);border-radius:6px">🔑 Remove secrets before sharing files with AI services.</div>' : ""}
    </div>
  `;

  document.body.appendChild(toast);

  // Animate in
  requestAnimationFrame(() => {
    toast.style.opacity = "1";
    toast.style.transform = "translateY(0)";
  });

  // Close button
  document
    .getElementById("pdf-secrets-toast-close")
    ?.addEventListener("click", () => toast.remove());

  // Auto-dismiss
  const duration = isWarning ? 12000 : 6000;
  setTimeout(() => {
    toast.style.opacity = "0";
    toast.style.transform = "translateY(-12px)";
    setTimeout(() => toast.remove(), 400);
  }, duration);
}

function escapeHtml(str: string): string {
  const el = document.createElement("span");
  el.textContent = str;
  return el.innerHTML;
}

console.log("[PDF Secrets Check] Content script loaded on", location.origin);
