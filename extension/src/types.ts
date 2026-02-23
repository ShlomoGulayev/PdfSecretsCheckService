/** Shared type definitions. */

export interface InspectRequest {
  /** The PDF file to inspect. */
  file: File;
  /** The origin (domain) of the page where the upload happened. */
  siteOrigin: string;
}

export interface InspectResponse {
  secret_detected: boolean | null;
  message: string;
  file_name: string;
  file_size: number;
  file_hash: string;
  text_length: number;
  site_origin: string;
  prompt_security_response?: Record<string, unknown>;
}

/** Messages passed between content script and background service worker. */
export type ExtensionMessage =
  | {
      type: "PDF_UPLOAD_DETECTED";
      payload: {
        fileName: string;
        fileSize: number;
        siteOrigin: string;
        /** base64 encoded PDF bytes */
        fileBase64: string;
      };
    }
  | {
      type: "SHOW_TOAST";
      payload: {
        secretDetected: boolean;
        message: string;
        fileName: string;
        fileSize: number;
        siteOrigin: string;
      };
    };
