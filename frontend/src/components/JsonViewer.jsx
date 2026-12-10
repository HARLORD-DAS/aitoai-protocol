import { useState } from "react";
import { download } from "../services/api";

export default function JsonViewer({ value, filename = "protocol.json", title = "JSON" }) {
  const [copied, setCopied] = useState(false);

  const copy = () => {
    navigator.clipboard?.writeText(JSON.stringify(value, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="json">
      <div className="json-head">
        <span>{title}</span>
        <div>
          <button type="button" onClick={copy}>
            {copied ? "Copied" : "Copy JSON"}
          </button>
          <button type="button" onClick={() => download(value, filename)}>
            Download JSON
          </button>
        </div>
      </div>
      <pre>{JSON.stringify(value, null, 2)}</pre>
    </div>
  );
}
