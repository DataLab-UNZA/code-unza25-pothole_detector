import Link from "next/link";

const steps = [
  ["1", "Upload", "Drag a dashcam video (MP4/AVI) on to the upload page."],
  ["2", "Keyframes", "Every 30th frame is extracted with OpenCV (capped at 300)."],
  ["3", "GPS overlay", "The speed, coordinates and time burned into each frame are read with OCR."],
  ["4", "Detection", "A YOLO model trained on potholes scans each keyframe."],
  ["5", "Map", "Each detection becomes a marker on a map of Zambia, with a close-up photo of the pothole."],
];

export default function Home() {
  return (
    <div className="max-w-4xl mx-auto px-6 py-12">
      <h1 className="text-4xl font-semibold tracking-tight leading-tight">From dashcam footage to a pothole map</h1>
      <p className="mt-4 text-lg text-muted max-w-2xl">
        An ordinary dashcam already records where the car is. This tool turns that footage into a geolocated
        inventory of road defects, frame by frame.
      </p>
      <ol className="mt-10 grid sm:grid-cols-5 gap-3">
        {steps.map(([n, t, d]) => (
          <li key={n} className="rounded-xl border border-rule bg-white p-4 shadow-card">
            <div className="text-rust font-bold text-2xl">{n}</div>
            <div className="font-bold mt-1">{t}</div>
            <div className="text-sm text-muted mt-1">{d}</div>
          </li>
        ))}
      </ol>
      <div className="mt-10 flex gap-4">
        <Link href="/results" className="rounded-lg bg-rust text-white px-5 py-3 font-medium hover:bg-orange-700 transition-colors">View the pothole map</Link>
        <Link href="/about" className="rounded-lg border border-rule bg-white px-5 py-3 font-medium hover:bg-parchment transition-colors">About this project</Link>
      </div>
    </div>
  );
}
