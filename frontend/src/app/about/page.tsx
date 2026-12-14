const steps = [
  ["1", "Record", "An ordinary dashcam records the drive; its overlay shows speed, GPS position and time."],
  ["2", "Keyframes", "One frame per second is taken from every clip of the drive."],
  ["3", "GPS overlay", "The overlay on each frame is read with OCR to place it on the map."],
  ["4", "Detection", "A YOLOv8 model trained on potholes scans each frame."],
  ["5", "Map", "Detections of the same pothole within 15 m are merged into one marker, with a close-up photo."],
];

export default function About() {
  return (
    <div className="max-w-4xl mx-auto px-6 py-10 w-full space-y-5 leading-relaxed">
      <h1 className="font-display text-3xl font-semibold tracking-tight">About the Road Condition Monitor</h1>
      <p>
        This map shows potholes found automatically in ordinary dashcam footage of Zambian roads. Each frame&apos;s
        GPS overlay is read with OCR, and an object-detection model (YOLOv8) flags potholes in the image. Every
        marker is a detection by the model, not a manual inspection, so some will be wrong. Colours show the
        model&apos;s confidence.
      </p>
      <h2 className="font-display text-xl font-semibold">How it works</h2>
      <ol className="grid gap-3 sm:grid-cols-5">
        {steps.map(([n, t, d]) => (
          <li key={n} className="rounded-xl border border-rule bg-white p-4 shadow-card">
            <div className="text-2xl font-bold text-rust">{n}</div>
            <div className="mt-1 font-bold">{t}</div>
            <div className="mt-1 text-sm text-muted">{d}</div>
          </li>
        ))}
      </ol>
      <h2 className="font-display text-xl font-semibold">Footage</h2>
      <p>
        All dashcam footage on the map so far was recorded by Lighton Phiri while driving on Zambian roads. Each
        pothole&apos;s popup names who recorded the footage it was found in.
      </p>
      <h2 className="font-display text-xl font-semibold">Privacy</h2>
      <p>
        Only close-up crops of the road surface around each detection are published. Full video frames, which may
        show people or number plates, are not made public.
      </p>
      <p>
        Visits are counted with Matomo, run by the DataLab Research Group on its own server (no third parties). It
        sets no cookies, respects your browser&apos;s &ldquo;Do Not Track&rdquo; setting and stores IP addresses
        shortened, so visitors cannot be identified. It records the pages opened and a few actions (opening a
        Google Maps link, using an area link in a popup, downloading the statistics as CSV) to show how the map is
        used. See the <a className="text-accent underline" href="https://datalab.unza.zm/privacy">DataLab privacy page</a>.
      </p>
      <h2 className="font-display text-xl font-semibold">Credits</h2>
      <p>
        Built by the <a className="text-rust underline" href="https://datalab.unza.zm">DataLab Research Group</a>,
        led by Dr Lighton Phiri. It extends a{" "}
        <a className="text-rust underline" href="https://datalab.unza.zm/publications/69">2024 undergraduate
        capstone project</a> on pothole detection and mapping. Source code:{" "}
        <a className="text-rust underline" href="https://github.com/DataLab-UNZA/code-unza25-pothole_detector">GitHub</a>.
      </p>
      <p className="text-sm text-muted">
        Base maps © OpenStreetMap contributors and Esri. Pothole model: Samdutse/pothole-yolov8 (Hugging Face). Ward and constituency boundaries (2016–2021):{" "}
        <a className="underline" href="https://doi.org/10.34740/kaggle/dsv/18483094">Zambia Electoral Geospatial Dataset</a>, DataLab Research Group (CC BY 4.0).
      </p>
    </div>
  );
}
