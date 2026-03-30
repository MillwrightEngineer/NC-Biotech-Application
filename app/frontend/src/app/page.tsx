"use client";

import type React from "react";
import { useRef, useState } from "react";

type UploadResponse = {
  uploaded_files: Array<{
    filename: string;
    content_type: string | null;
    size: number;
    path: string;
  }>;
};

export default function Home() {
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const [result, setResult] = useState<UploadResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    setSelectedFiles(Array.from(event.target.files ?? []));
    setResult(null);
    setError(null);
  };

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (selectedFiles.length === 0) {
      setError("Select at least one file to upload.");
      return;
    }

    const formData = new FormData();
    selectedFiles.forEach((file) => formData.append("files", file));

    setIsUploading(true);
    setError(null);
    setResult(null);

    try {
      const response = await fetch("/api/upload", {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        let message = "Upload failed.";

        try {
          const errorData = (await response.json()) as { error?: string };
          message = errorData.error ?? message;
        } catch {
          message = "Upload failed.";
        }

        throw new Error(message);
      }

      const data: UploadResponse = await response.json();
      setResult(data);
    } catch (uploadError) {
      setError(
        uploadError instanceof Error ? uploadError.message : "Upload failed."
      );
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <main className="page">
      <section className="panel">
        <h1>Dataset Upload</h1>
        <form onSubmit={handleSubmit} className="upload-form">
          <input
            ref={inputRef}
            type="file"
            multiple
            onChange={handleFileChange}
            className="file-input"
          />
          <button
            type="button"
            onClick={() => inputRef.current?.click()}
            disabled={isUploading}
          >
            Browse
          </button>
          <button type="submit" disabled={isUploading}>
            {isUploading ? "Uploading..." : "Upload Files"}
          </button>
        </form>

        {selectedFiles.length > 0 ? (
          <ul className="file-list">
            {selectedFiles.map((file) => (
              <li key={`${file.name}-${file.lastModified}`}>
                {file.name} ({file.size} bytes)
              </li>
            ))}
          </ul>
        ) : null}

        {error ? <p className="error">{error}</p> : null}

        {result ? (
          <pre className="result">{JSON.stringify(result, null, 2)}</pre>
        ) : null}
      </section>
    </main>
  );
}
