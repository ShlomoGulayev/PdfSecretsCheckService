/**
 * Background service worker (Manifest V3).
 *
 * Receives PDF_UPLOAD_DETECTED messages from the content script, sends the
 * file to the backend inspection service, and relays results back via a
 * SHOW_TOAST message (and optionally a Chrome notification).
 */

import { CONFIG } from "./config";
import type { ExtensionMessage, InspectResponse } from "./types";

// ---------------------------------------------------------------------------
// Message listener
// ---------------------------------------------------------------------------

chrome.runtime.onMessage.addListener(
  (
    message: ExtensionMessage,
    sender: chrome.runtime.MessageSender,
    _sendResponse: (response?: unknown) => void
  ) => {
    if (message.type === "PDF_UPLOAD_DETECTED") {
      handleInspection(message.payload, sender.tab?.id).catch((err) =>
        console.error("[PDF Secrets Check] Inspection pipeline error:", err)
      );
    }
    // Return false – we don't need to keep the message channel open
    return false;
  }
);

// ---------------------------------------------------------------------------
// Inspection pipeline
// ---------------------------------------------------------------------------

async function handleInspection(
  payload: {
    fileName: string;
    fileSize: number;
    siteOrigin: string;
    fileBase64: string;
  },
  tabId?: number
): Promise<void> {
  console.log(
    `[PDF Secrets Check] Inspecting ${payload.fileName} from ${payload.siteOrigin}`
  );

  try {
    // Decode base64 → binary
    const binaryString = atob(payload.fileBase64);
    const bytes = new Uint8Array(binaryString.length);
    for (let i = 0; i < binaryString.length; i++) {
      bytes[i] = binaryString.charCodeAt(i);
    }

    // Check size limit
    if (bytes.length > CONFIG.MAX_FILE_SIZE) {
      console.warn(
        `[PDF Secrets Check] File too large (${bytes.length} bytes), skipping`
      );
      sendToast(tabId, {
        secretDetected: false,
        message: "File too large for inspection",
        fileName: payload.fileName,
        fileSize: payload.fileSize,
        siteOrigin: payload.siteOrigin,
      });
      return;
    }

    // Build multipart form
    const blob = new Blob([bytes], { type: "application/pdf" });
    const formData = new FormData();
    formData.append("file", blob, payload.fileName);
    formData.append("site_origin", payload.siteOrigin);

    // Send to backend
    const url = `${CONFIG.BACKEND_URL}${CONFIG.INSPECT_ENDPOINT}`;
    const resp = await fetch(url, {
      method: "POST",
      body: formData,
    });

    const result: InspectResponse = await resp.json();

    console.log("[PDF Secrets Check] Inspection result:", result);

    // Notify the content script to show a toast
    sendToast(tabId, {
      secretDetected: !!result.secret_detected,
      message: result.message,
      fileName: result.file_name,
      fileSize: result.file_size,
      siteOrigin: result.site_origin,
    });

    // Also show a Chrome notification if a secret was detected
    if (result.secret_detected) {
      showChromeNotification(payload.fileName, payload.siteOrigin);
    }
  } catch (err) {
    console.error("[PDF Secrets Check] Failed to inspect PDF:", err);
    // Notify user of service error (non-blocking)
    sendToast(tabId, {
      secretDetected: false,
      message: `Inspection service unavailable: ${(err as Error).message ?? "unknown error"}`,
      fileName: payload.fileName,
      fileSize: payload.fileSize,
      siteOrigin: payload.siteOrigin,
    });
  }
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function sendToast(
  tabId: number | undefined,
  payload: ExtensionMessage & { type: "SHOW_TOAST" } extends { payload: infer P }
    ? P
    : never
): void {
  if (tabId == null) return;
  const msg: ExtensionMessage = { type: "SHOW_TOAST", payload };
  chrome.tabs.sendMessage(tabId, msg).catch(() => {
    // Tab may have navigated away; ignore.
  });
}

function showChromeNotification(fileName: string, siteOrigin: string): void {
  chrome.notifications.create({
    type: "basic",
    iconUrl: "icons/icon128.png",
    title: "⚠️ Secret Detected in PDF",
    message: `"${fileName}" uploaded to ${siteOrigin} may contain secrets. Remove secrets before sharing.`,
    priority: 2,
  });
}
