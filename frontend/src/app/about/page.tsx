export default function About() {
  return (
    <div className="max-w-3xl mx-auto px-6 py-10 w-full space-y-5 leading-relaxed">
      <h1 className="text-3xl font-semibold tracking-tight">About the Road Condition Monitor</h1>
      <p>
        This map shows potholes found automatically in ordinary dashcam footage of Zambian roads. Each frame&apos;s
        GPS overlay is read with OCR, and an object-detection model (YOLOv8) flags potholes in the image. Every
        marker is a detection by the model, not a manual inspection, so some will be wrong. Colours show the
        model&apos;s confidence.
      </p>
      <h2 className="text-xl font-semibold">Privacy</h2>
      <p>
        Only close-up crops of the road surface around each detection are published. Full video frames, which may
        show people or number plates, are not made public.
      </p>
      <h2 className="text-xl font-semibold">Credits</h2>
      <p>
        Built by the <a className="text-rust underline" href="https://datalab.unza.zm">DataLab Research Group</a>,
        led by Dr Lighton Phiri. It extends a{" "}
        <a className="text-rust underline" href="https://datalab.unza.zm/publications/69">2024 undergraduate
        capstone project</a> on pothole detection and mapping. Source code:{" "}
        <a className="text-rust underline" href="https://github.com/DataLab-UNZA/code-unza25-pothole_detector">GitHub</a>.
      </p>
      <p className="text-sm text-muted">
        Base maps © OpenStreetMap contributors and Esri. Pothole model: Samdutse/pothole-yolov8 (Hugging Face).
      </p>
    </div>
  );
}
