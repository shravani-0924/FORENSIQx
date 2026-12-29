
import { useEffect, useState } from "react";

export default function EvidenceUpload() {
  const [files, setFiles] = useState([]);

  useEffect(() => {
    return () => files.forEach(item => URL.revokeObjectURL(item.url));
  }, [files]);

  function addFiles(event) {
    const selected = Array.from(event.target.files || []);
    const items = selected.map(file => ({
      id: crypto.randomUUID(),
      file,
      url: URL.createObjectURL(file),
      name: file.name,
      size: file.size,
      type: file.type || "Unknown"
    }));
    setFiles(previous => [...previous, ...items]);
    event.target.value = "";
  }

  function removeFile(id) {
    setFiles(previous => {
      const item = previous.find(file => file.id === id);
      if (item) URL.revokeObjectURL(item.url);
      return previous.filter(file => file.id !== id);
    });
  }

  async function calculateHash(file) {
    const buffer = await file.arrayBuffer();
    const digest = await crypto.subtle.digest("SHA-256", buffer);
    return Array.from(new Uint8Array(digest))
      .map(byte => byte.toString(16).padStart(2, "0")).join("");
  }

  async function showHash(item) {
    try {
      const hash = await calculateHash(item.file);
      alert(`SHA-256:\n${hash}`);
    } catch {
      alert("Could not calculate file hash.");
    }
  }

  return (
    <main style={{ padding: 24, color: "#e8edf5" }}>
      <h1>Evidence Upload & Preview</h1>
      <p style={{ color: "#9aa9bc" }}>
        Add local evidence files and inspect their metadata.
        Files remain in this browser session; they are not uploaded to the server.
      </p>

      <section style={{
        padding: 24, border: "1px dashed #398b99",
        borderRadius: 12, background: "#151e2d"
      }}>
        <h3>Select evidence files</h3>
        <input type="file" multiple onChange={addFiles} />
        <p style={{ color: "#9aa9bc", fontSize: 13 }}>
          Supports images, PDFs, documents, logs and other local files.
        </p>
      </section>

      <h2>Evidence records ({files.length})</h2>

      {files.map(item => (
        <section key={item.id} style={{
          background: "#151e2d", border: "1px solid #34445a",
          borderRadius: 10, padding: 16, marginTop: 12
        }}>
          <strong>{item.name}</strong>
          <p>Size: {(item.size / 1024).toFixed(2)} KB</p>
          <p>Type: {item.type}</p>

          {item.type.startsWith("image/") && (
            <img src={item.url} alt={item.name}
              style={{ maxWidth: 220, maxHeight: 160, objectFit: "contain" }} />
          )}

          {item.type === "application/pdf" && (
            <p><a href={item.url} target="_blank" rel="noreferrer">Preview PDF</a></p>
          )}

          <div style={{ display: "flex", gap: 10, marginTop: 12 }}>
            <button onClick={() => showHash(item)}>Calculate SHA-256</button>
            <button onClick={() => removeFile(item.id)}>Remove</button>
          </div>
        </section>
      ))}
    </main>
  );
}
