import { useState } from "react";
import axios from "axios";
import { BASE_URL } from "../config";

function KnowledgeSources() {
  const [files, setFiles] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [url, setUrl] = useState("");
  const [urls, setUrls] = useState([]);
  const [uploadingDocs, setUploadingDocs] = useState(false);
  const [uploadingUrls, setUploadingUrls] = useState(false);
  const [docError, setDocError] = useState("");
  const [urlError, setUrlError] = useState("");

  /* Upload documents */
  const uploadDocuments = async () => {
    if (files.length === 0) {
      setDocError("Please select at least one file.");
      return;
    }
    setDocError("");
    setUploadingDocs(true);

    const formData = new FormData();
    for (let i = 0; i < files.length; i++) {
      formData.append("files", files[i]);
    }

    try {
      await axios.post(`${BASE_URL}/upload-document`, formData, { timeout: 60000 });     
      const newDocs = Array.from(files).map(f => f.name);
      setDocuments(prev => [...prev, ...newDocs.filter(n => !prev.includes(n))]);
      setFiles([]);
      // Reset file input
      document.getElementById("file-input").value = "";
    } catch (error) {
      setDocError("Upload failed: " + (error.response?.data?.detail || error.message));
    }

    setUploadingDocs(false);
  };

  /* Remove document */
  const removeDocument = async (doc) => {
    try {
      await axios.delete(`${BASE_URL}/remove-document`, { data: { filename: doc } });
      setDocuments(prev => prev.filter(d => d !== doc));
    } catch (error) {
      alert("Failed to remove document: " + (error.response?.data?.detail || error.message));
    }
  };

  /* Validate and add URL to list */
  const addUrl = () => {
    const trimmed = url.trim();
    if (!trimmed) return;

    if (!trimmed.startsWith("http://") && !trimmed.startsWith("https://")) {
      setUrlError("URL must start with http:// or https://");
      return;
    }
    if (urls.includes(trimmed)) {
      setUrlError("This URL has already been added.");
      return;
    }
    setUrlError("");
    setUrls(prev => [...prev, trimmed]);
    setUrl("");
  };

  /* Send URLs to backend */
  const uploadUrls = async () => {
    if (urls.length === 0) {
      setUrlError("Add at least one URL first.");
      return;
    }
    setUrlError("");
    setUploadingUrls(true);

    try {
      await axios.post(`${BASE_URL}/add-website`, { urls });
      alert(`✅ ${urls.length} website(s) added successfully!`);
    } catch (error) {
      setUrlError("Failed: " + (error.response?.data?.detail || error.message));
    }

    setUploadingUrls(false);
  };

  /* Remove URL */
  const removeUrl = (u) => setUrls(prev => prev.filter(item => item !== u));

  const handleKeyDown = (e) => {
    if (e.key === "Enter") addUrl();
  };

  return (
    <div className="knowledge-panel">
      <div className="panel-header">
        <div className="panel-icon">📚</div>
        <div>
          <h2>Knowledge Base</h2>
          <p className="desc">Add documents or websites to query</p>
        </div>
      </div>

      {/* Upload Documents */}
      <div className="section">
        <div className="section-title">
          <span className="section-icon">📄</span> Documents
          {documents.length > 0 && <span className="badge">{documents.length}</span>}
        </div>

        <label className="file-drop" htmlFor="file-input">
          <span className="file-drop-icon">⬆️</span>
          <span className="file-drop-text">
            {files.length > 0 ? `${files.length} file(s) selected` : "Click to select files"}
          </span>
          <span className="file-drop-hint">PDF, DOCX, TXT supported</span>
        </label>

        <input
          id="file-input"
          type="file"
          multiple
          accept=".pdf,.docx,.txt"
          style={{ display: "none" }}
          onChange={(e) => { setFiles(e.target.files); setDocError(""); }}
        />

        {docError && <div className="error-msg-small">{docError}</div>}

        <button
          className="primary-btn"
          onClick={uploadDocuments}
          disabled={uploadingDocs || files.length === 0}
        >
          {uploadingDocs ? <><span className="btn-spinner" /> Uploading...</> : "Upload Documents"}
        </button>

        {documents.length > 0 && (
          <div className="items-list">
            {documents.map((doc, i) => (
              <div key={i} className="source-item">
                <span className="item-icon">📝</span>
                <span className="item-name" title={doc}>{doc}</span>
                <button className="remove-btn" onClick={() => removeDocument(doc)} title="Remove">✕</button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Add Websites */}
      <div className="section">
        <div className="section-title">
          <span className="section-icon">🌐</span> Websites
          {urls.length > 0 && <span className="badge">{urls.length}</span>}
        </div>

        <div className="url-input-row">
          <input
            className="url-input"
            placeholder="https://example.com"
            value={url}
            onChange={(e) => { setUrl(e.target.value); setUrlError(""); }}
            onKeyDown={handleKeyDown}
          />
          <button className="add-url-btn" onClick={addUrl} disabled={!url.trim()}>+</button>
        </div>

        {urlError && <div className="error-msg-small">{urlError}</div>}

        {urls.length > 0 && (
          <>
            <div className="items-list">
              {urls.map((u, i) => (
                <div key={i} className="source-item">
                  <span className="item-icon">🔗</span>
                  <span className="item-name" title={u}>{u}</span>
                  <button className="remove-btn" onClick={() => removeUrl(u)} title="Remove">✕</button>
                </div>
              ))}
            </div>

            <button
              className="primary-btn"
              onClick={uploadUrls}
              disabled={uploadingUrls}
            >
              {uploadingUrls ? <><span className="btn-spinner" /> Processing...</> : `Add ${urls.length} Website(s)`}
            </button>
          </>
        )}
      </div>
    </div>
  );
}

export default KnowledgeSources;