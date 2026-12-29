
import { useState } from "react";

const styles = {
  page: { padding: "24px", color: "var(--text-primary, #e8edf5)", maxWidth: "1100px", margin: "auto" },
  panel: { background: "var(--surface, #151e2d)", border: "1px solid var(--border, #29364a)", borderRadius: "12px", padding: "20px", marginTop: "18px" },
  input: { width: "100%", padding: "12px", marginTop: "8px", borderRadius: "8px", border: "1px solid #34445a", background: "#0c1421", color: "#fff", boxSizing: "border-box" },
  button: { padding: "11px 18px", marginTop: "16px", border: 0, borderRadius: "8px", background: "#168b91", color: "white", cursor: "pointer" },
  muted: { color: "#9aa9bc", fontSize: "13px" }
};

const features = {
  contradiction: ["AI Contradiction Detective", "Compare statements and identify possible inconsistencies."],
  missing: ["Missing Evidence Detector", "Record expected evidence and identify missing items."],
  alternative: ["Alternative Explanation Generator", "Explore alternative explanations for recorded observations."],
  dna: ["Digital Evidence DNA", "Calculate a SHA-256 hash for a local evidence file."],
  timeline: ["Forensic Time Machine", "Create and review an investigation event timeline."],
  truth: ["AI Report Truth Checker", "Review report statements and flag items requiring verification."],
  privacy: ["Privacy Guardian", "Preview masking of personal information in text."],
  blindspot: ["Investigator Blind Spot Detector", "Review investigation gaps and unanswered questions."],
  handover: ["One-Click Case Handover", "Prepare a structured case handover summary."],
  diff: ["Forensic Report Diff", "Compare two report versions."],
  translator: ["Multilingual Report Translator", "Prepare report text for translation."]
};

export default function FeatureWorkbench({ feature = "contradiction" }) {
  const [text, setText] = useState("");
  const [secondText, setSecondText] = useState("");
  const [result, setResult] = useState("");
  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState(false);

  const [title, description] = features[feature] || features.contradiction;

  async function analyze() {
    setBusy(true);
    setResult("");

    try {
      if (feature === "dna") {
        if (!file) throw new Error("Choose an evidence file first.");
        const buffer = await file.arrayBuffer();
        const digest = await crypto.subtle.digest("SHA-256", buffer);
        const hash = Array.from(new Uint8Array(digest))
          .map(byte => byte.toString(16).padStart(2, "0")).join("");
        setResult(`File: ${file.name}\nSHA-256: ${hash}\nThis is a locally calculated hash, not a complete forensic verification.`);
      } else if (feature === "privacy") {
        const masked = text
          .replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi, "[REDACTED EMAIL]")
          .replace(/\b\d{10}\b/g, "[REDACTED PHONE]")
          .replace(/\b\d{12}\b/g, "[REDACTED ID]");
        setResult(masked || "Enter text to preview privacy masking.");
      } else if (feature === "diff") {
        setResult(text === secondText
          ? "The two text entries are identical."
          : `The entries differ.\nVersion 1 characters: ${text.length}\nVersion 2 characters: ${secondText.length}\nDetailed forensic comparison is not connected.`);
      } else if (feature === "handover") {
        setResult(JSON.stringify({
          caseSummary: text,
          handoverNotes: secondText,
          preparedAt: new Date().toISOString(),
          status: "Demo export – review before official use"
        }, null, 2));
      } else {
        setResult(
          text.trim()
            ? `Demo review for ${title}\n\nInput received (${text.length} characters).\n\nThis prototype records the input for review. Real AI analysis requires the PC1 backend API. Do not treat this result as a forensic conclusion.`
            : "Enter investigation details before starting."
        );
      }
    } catch (error) {
      setResult(error.message || "Unable to process this input.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main style={styles.page}>
      <p style={styles.muted}>FORENSIQ / INVESTIGATION TOOLS</p>
      <h1>{title}</h1>
      <p style={styles.muted}>{description}</p>

      <section style={styles.panel}>
        {feature === "dna" ? (
          <>
            <label>Evidence file</label>
            <input style={styles.input} type="file" onChange={e => setFile(e.target.files?.[0] || null)} />
            {file && <p style={styles.muted}>Selected: {file.name} ({file.size} bytes)</p>}
          </>
        ) : (
          <>
            <label>{feature === "diff" ? "Report version 1" : "Investigation details / report text"}</label>
            <textarea
              style={{ ...styles.input, minHeight: "150px", resize: "vertical" }}
              value={text}
              onChange={e => setText(e.target.value)}
              placeholder="Enter or paste investigation information here..."
            />
          </>
        )}

        {["diff", "handover"].includes(feature) && (
          <>
            <label>{feature === "diff" ? "Report version 2" : "Handover notes"}</label>
            <textarea
              style={{ ...styles.input, minHeight: "110px" }}
              value={secondText}
              onChange={e => setSecondText(e.target.value)}
              placeholder="Enter additional information..."
            />
          </>
        )}

        <button style={styles.button} onClick={analyze} disabled={busy}>
          {busy ? "Processing..." : "Run Demo Analysis"}
        </button>
      </section>

      {result && (
        <section style={styles.panel}>
          <h2>Processing Result</h2>
          <pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", color: "#b9d9dc" }}>{result}</pre>
        </section>
      )}

      <p style={styles.muted}>
        Prototype mode: results are demonstrations. Connect the PC1 backend for actual forensic processing.
      </p>
    </main>
  );
}
