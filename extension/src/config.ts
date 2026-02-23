/** Configuration constants for the PDF Secrets Check extension. */

export const CONFIG = {
  /** URL of the backend inspection service. */
  BACKEND_URL: "http://localhost:8000",

  /** Endpoint path for PDF inspection. */
  INSPECT_ENDPOINT: "/inspectPdf",

  /** Maximum file size in bytes the extension will send (25 MB). */
  MAX_FILE_SIZE: 25 * 1024 * 1024,

  /** Duration in ms to show the toast notification. */
  TOAST_DURATION_MS: 8000,
} as const;
