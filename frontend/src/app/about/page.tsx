const steps = [
  ["1", "Record", "An ordinary dashcam records the drive; its overlay shows speed, GPS position and time."],
  ["2", "Keyframes", "About one or two frames per second are taken from every clip of the drive."],
  ["3", "GPS overlay", "The overlay on each frame is read with OCR; impossible jumps are rejected and gaps interpolated."],
  ["4", "Detection", "A YOLOv8 model trained on potholes scans each frame (kept at 40% confidence or more)."],
  ["5", "Merge", "Detections of the same pothole within 15 m in one trip become one marker, with a close-up photo."],
  ["6", "Areas", "Each marker is given its province, district, constituency and ward (2016–2021 boundaries)."],
  ["7", "Publish", "Checked runs are copied to the DataLab server and appear on this map."],
];

/** Where each part runs: the model runs before publishing, so the website only serves stored results. */
const tiers = [
  { title: "Processing (laptop, offline)", items: ["Dashcam clips (read only)", "Keyframes + OCR of the GPS overlay", "Pothole model (YOLOv8, ONNX Runtime)", "Job: detections, route, statistics, crops"] },
  { title: "DataLab server", items: ["Import into a SQLite database", "Web service (FastAPI): read-only JSON API", "Apache: serves this site and forwards /api"] },
  { title: "Your browser", items: ["This web app (Next.js, Leaflet map)", "Asks the API for trips, potholes and statistics", "Offline copy: same app with the data as files (GitHub Pages)"] },
];

function Tier({ title, items }: { title: string; items: string[] }) {
  return (
    <div className="flex-1 rounded-xl border border-rule bg-white p-4 shadow-card">
      <div className="font-bold">{title}</div>
      <ul className="mt-2 space-y-1.5 text-sm text-muted">
        {items.map((i) => <li key={i} className="rounded-md bg-parchment/60 px-2 py-1">{i}</li>)}
      </ul>
    </div>
  );
}
const Arrow = ({ label }: { label: string }) => (
  <div className="flex shrink-0 flex-col items-center justify-center px-1 py-1 text-center text-xs text-muted sm:w-20">
    <span className="text-xl leading-none text-rust" aria-hidden><span className="sm:hidden">↓</span><span className="hidden sm:inline">→</span></span>
    <span>{label}</span>
  </div>
);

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
      <ol className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {steps.map(([n, t, d]) => (
          <li key={n} className="rounded-xl border border-rule bg-white p-4 shadow-card">
            <div className="text-2xl font-bold text-rust">{n}</div>
            <div className="mt-1 font-bold">{t}</div>
            <div className="mt-1 text-sm text-muted">{d}</div>
          </li>
        ))}
      </ol>
      <h2 className="font-display text-xl font-semibold">How the parts fit together</h2>
      <p>
        The pothole model does not run when you open this page. Footage is processed in advance on a laptop; the
        finished runs are published to the DataLab server, whose web service (API) hands the stored results to this
        app as JSON. This keeps the site fast and cheap to run, and means full video frames never leave the laptop.
      </p>
      <div className="flex flex-col items-stretch sm:flex-row">
        <Tier {...tiers[0]} /><Arrow label="publish (SSH)" /><Tier {...tiers[1]} /><Arrow label="HTTPS / JSON" /><Tier {...tiers[2]} />
      </div>
      <p className="text-sm text-muted">
        Separately, student annotators marked potholes by hand on 1,124 sample frames in a labelling tool; these are
        used to measure how often the model is right, for the research paper.
      </p>
      <h2 className="font-display text-xl font-semibold">Roads driven more than once</h2>
      <p>
        Many roads were driven on several trips. <b>Latest survey</b>, the map&apos;s starting view, shows each road as its most
        recent trip found it. The rule works road by road, not trip by trip: a detection is hidden only when a later trip
        passed within 20 metres of it in the same direction, so trips that share only part of a route are handled
        correctly. If the later trip detected nothing there, the older marker is still hidden. <b>All surveys</b> shows every trip.
      </p>
      <p>
        <b>Compare periods</b> sets two years side by side on road driven in both, in stretches of up to 500 metres that
        follow the road. A stretch is marked &ldquo;fewer detected&rdquo; or &ldquo;more detected&rdquo; only when the difference is larger than
        trips made weeks apart usually show, after allowing for footage read at more frames per second. Boxes that cannot be potholes are
        left out (the car&apos;s own dashboard, trees, walls), and stretches filmed mostly in the dark are not judged. It never says &ldquo;repaired&rdquo;: in our test on 1,124 frames the model found 8 of 201
        potholes, so a missing detection is a place to check, not proof that a road was fixed. We looked at the photos of
        every stretch flagged by December 2026, and none showed a real change in the road.
      </p>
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
        Google Maps link, using an area link in a popup, switching survey view, downloading figures as CSV) to show how the map is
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
        Base maps © OpenStreetMap contributors and Esri. Pothole model: Samdutse/pothole-yolov8 (YOLOv8s, Hugging Face). Ward and constituency boundaries (2016–2021):{" "}
        <a className="underline" href="https://doi.org/10.34740/kaggle/dsv/18483094">Zambia Electoral Geospatial Dataset</a>, DataLab Research Group (CC BY 4.0).
      </p>
    </div>
  );
}
