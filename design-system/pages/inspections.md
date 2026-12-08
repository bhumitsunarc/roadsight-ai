# Inspections Page Overrides

> **PROJECT:** RoadSight AI
> **Route:** `/inspections`
> **Page Type:** Media Intake & Inspection Registry

> Rules in this file **override** `design-system/MASTER.md`. All unspecified tokens inherit from `MASTER.md`.

---

## Page-Specific Rules

### Layout Overrides
- **Max Width:** `1440px` fluid workspace (`12-column` grid).
- **Split Intake:** Top `5/7` split on desktop (`lg:col-span-5` drag-and-drop image/video uploader + metadata form, `lg:col-span-7` searchable/filterable inspection history table).
- **Detail Inspection:** Slide-over drawer (`max-w-[540px]`) displaying inspection metadata, stored media metadata (`storage_key`, SHA-256 checksum, MIME type, size), and `cv_pipeline_status` (`not_integrated` / `queued_stub`).

### Component Overrides
- **Drag-and-Drop Dropzone:** Dashed `2px` border (`border-dashed border-input`) with keyboard-accessible file picker button (`min-h-[44px]`), explicit MIME/extension rules (`.jpg`, `.jpeg`, `.png`, `.webp`, `.mp4`, `.mov`, `.webm`; `50 MB` max), and live Axios `onUploadProgress` progress bar (`tabular-nums`).
- **Error Feedback:** Inline validation alerts for unsupported files (`415`), empty files (`400`), or oversized payloads (`413`).
