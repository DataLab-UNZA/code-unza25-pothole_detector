import VideoUpload from "@/components/VideoUpload";

export default function UploadPage() {
  return (
    <div className="max-w-3xl mx-auto px-6 py-10 w-full">
      <h1 className="text-3xl font-semibold tracking-tight">Upload dashcam footage</h1>
      <p className="text-muted mt-2">Uploads are open to DataLab staff only; the results map is public.
        A 3-minute clip takes about 5–10 minutes on the server.</p>
      <p className="text-muted mt-2">
        The GPS overlay (for example <code>49 KM/H S15.39546 E28.34733 29/03/2024 08:35:17</code>) must be visible
        along the bottom of the frame.
      </p>
      <div className="mt-8"><VideoUpload /></div>
    </div>
  );
}
