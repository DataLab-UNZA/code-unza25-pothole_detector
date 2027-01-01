import { detectionsCsvUrl } from "@/lib/api";
import { REPO, versions } from "@/lib/versions";
const steps = [
  ["1", "Record", "An ordinary dashcam records the drive; its overlay shows speed, GPS position and time."],
  ["2", "Keyframes", "About one or two frames per second are taken from every clip of the drive."],
  ["3", "GPS overlay", "The overlay on each frame is read with OCR; impossible jumps are rejected and gaps interpolated."],
  ["4", "Detection", "A YOLOv8 model trained on potholes scans each frame (kept at 40% confidence or more)."],
  ["5", "Merge", "Detections within 15 m of each other in one trip become one marker, with a close-up photo. Potholes close together are joined, so one marker may cover more than one pothole."],
  ["6", "Areas", "Each marker is given its province, district, constituency and ward (2016–2021 boundaries)."],
  ["7", "Publish", "Number plates and faces found in the photos are blurred; checked runs are copied to the DataLab server and appear on this map."],
];

/** Where each part runs: the model runs before publishing, so the website only serves stored results. */
const tiers = [
  { title: "Processing (commodity computer, offline)", items: ["Dashcam clips (read only)", "Keyframes + OCR of the GPS overlay", "Pothole model (YOLOv8, ONNX Runtime)", "Job: detections, route, statistics, crops"] },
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
/** draw.io diagrams made for the research paper (paper repository, figures/drawio/). */
const base = process.env.NEXT_PUBLIC_BASE_PATH || "";
const diagrams = [
  ["architecture", 973, 756, "Architecture", "The commodity computer that processes the footage, the DataLab server, public access, and the separate branch used to measure the model."],
  ["pipeline", 986, 356, "Processing steps", "From a dashcam clip to a marker on the map."],
  ["interaction-sequence", 1066, 756, "What happens when you use the map", "The requests between your browser, the server and the map services."],
] as const;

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
      <p className="text-sm text-muted">
        Current release: version 2.0.0, December 24, 2026. <a className="text-accent underline" href="#versions">See what has changed</a>.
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
        The pothole model does not run when you open this page. Footage is processed in advance on a commodity computer; the
        finished runs are published to the DataLab server, whose web service (API) hands the stored results to this
        app as JSON. This keeps the site fast and cheap to run, and means the videos themselves are not published.
      </p>
      <div className="flex flex-col items-stretch sm:flex-row">
        <Tier {...tiers[0]} /><Arrow label="publish (SSH)" /><Tier {...tiers[1]} /><Arrow label="HTTPS / JSON" /><Tier {...tiers[2]} />
      </div>
      <p className="text-sm text-muted">
        Separately, student annotators marked potholes by hand on 1,124 sample frames in a labelling tool; these are
        used to measure how often the model is right, for{" "}
        <a className="text-accent underline" href="https://arxiv.org/abs/2612.43206">the research paper</a>. You can{" "}
        <a className="text-accent underline" href="https://datalab.unza.zm/apps/pothole-labelling/demo.html">try the labelling tool</a> with a few sample images.
      </p>
      <h3 className="font-bold">Detailed diagrams</h3>
      <div className="space-y-5">
        {diagrams.map(([f, w, h, t, d]) => (
          <figure key={f} className="rounded-xl border border-rule bg-white p-3 shadow-card">
            <a href={`${base}/diagrams/${f}.svg`} target="_blank" rel="noopener">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={`${base}/diagrams/${f}.svg`} width={w} height={h} alt={`${t}: ${d}`} loading="lazy" className="h-auto w-full" />
            </a>
            <figcaption className="mt-2 text-sm text-muted"><b>{t}.</b> {d} Select the diagram to open it full size.</figcaption>
          </figure>
        ))}
      </div>
      <h2 id="hidden" className="scroll-mt-20 font-display text-xl font-semibold">Detections that are hidden</h2>
      <p>
        Many boxes drawn by the model are not potholes. They are left off the maps and out of every count when one
        of these applies:
      </p>
      <ul className="list-disc space-y-1 pl-5">
        <li><b>Same place on the screen:</b> at least five other boxes of the same trip and day are in nearly the same place on
          the picture (overlap of 80% or more). The road moves past, so this is part of the car, such as the dashboard.</li>
        <li><b>Very large:</b> the box covers more than a tenth of the picture. These are mostly trees, walls and verges.</li>
        <li><b>Above the road:</b> the box ends in the upper part of the picture (above row 600 of 1,440), where there is sky, trees and street lamps.</li>
        <li><b>On a vehicle:</b> the box is on a car, lorry or bicycle, such as a wheel or a light, as seen in its photo by the project lead.</li>
        <li><b>No road damage in the photo:</b> either the project lead looked at the photo and saw none, or the photo filter found none.
          The filter is a small program that learned from his answers. It reads each close-up photo after the pothole model has finished,
          and mostly finds kerbs, vehicles, road markings, plants, shadows and lights.</li>
      </ul>
      <p>
        In December 2026 these rules hid 8,160 of 17,674 detections, 6,134 of them by the photo filter alone. Nothing is deleted: the{" "}
        <a className="text-accent underline" href={detectionsCsvUrl}>file with every detection (CSV)</a> lists the hidden ones with the rule.
      </p>
      <h2 id="how-many-are-real" className="scroll-mt-20 font-display text-xl font-semibold">How many markers are real</h2>
      <p>
        <b>About 4 in 10 markers on the map show road damage.</b> The project lead looked at the photos of 900 markers picked at random
        before the filter was added. The table shows what he saw, and what is left when the filter is applied to the same photos.
      </p>
      <div className="overflow-x-auto">
        <table className="w-full max-w-xl text-left text-sm">
          <thead><tr className="border-b border-rule"><th className="py-1.5 pr-3">In the photo</th><th className="py-1.5 pr-3">Before the filter</th><th className="py-1.5">After the filter</th></tr></thead>
          <tbody>
            {[["Road damage", "206 (23%)", "203 (38%)"], ["Repaired patch in good condition", "120 (13%)", "110 (21%)"],
              ["No damage, or on a vehicle", "332 (37%)", "51 (10%)"], ["Unclear", "242 (27%)", "166 (31%)"], ["All", "900", "530"]].map(([a, b, c]) => (
              <tr key={a} className="border-b border-rule"><td className="py-1.5 pr-3">{a}</td><td className="py-1.5 pr-3">{b}</td><td className="py-1.5">{c}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-sm text-muted">
        Road damage means a pothole or a broken road edge or surface. The filter was tested only on photos that it had not learned from.
        One person gave all the answers, from small photos, so treat these shares as a guide. A marker is a place to check, not a confirmed pothole.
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
        trips made weeks apart usually show, after allowing for footage read at more frames per second. Stretches filmed mostly in the dark are not judged. It never says &ldquo;repaired&rdquo;: in our test on 1,124 frames the model found 8 of 201
        potholes, so a missing detection is a place to check, not proof that a road was fixed. We looked at the photos of
        every stretch flagged by December 2026, and none showed a real change in the road. This view is an early version: most
        stretches have too few confirmed detections to be judged, and about 1 in 7 of those judged differ even between trips made weeks
        apart, so its totals should not be read as repairs or new damage.
      </p>
      <h2 className="font-display text-xl font-semibold">Footage</h2>
      <p>
        All dashcam footage on the map so far was recorded by Lighton Phiri while driving on Zambian roads. Each
        pothole&apos;s popup names who recorded the footage it was found in.
      </p>
      <h2 className="font-display text-xl font-semibold">Privacy</h2>
      <p>
        For each marker, the map shows a close-up photo, the strip with the GPS text and a link to the whole original
        image. The videos are not made public. The images can show vehicles, people passing by or part of the street, so
        number plates, faces and the heads of people are blurred where software found them. The project lead then looked
        for anything missed. In December 2026 he checked all 581 blurred close-up photos and 300 others picked at random. In
        January 2027 he checked 60 of the 9,514 original images. He found no readable number plate or recognisable face.
      </p>
      <p>
        A small plate or face may still have been missed. If you see one, or want a photo removed, write to{" "}
        <a className="text-accent underline" href="mailto:lighton.phiri@unza.ac.zm?subject=Road%20Condition%20Monitor%20photo">lighton.phiri@unza.ac.zm</a>{" "}
        with the place and date shown in the popup.
      </p>
      <p>
        Visits are counted with Matomo, run by the DataLab Research Group on its own server (no third parties). It
        sets no cookies, respects your browser&apos;s &ldquo;Do Not Track&rdquo; setting and stores IP addresses
        shortened, so visitors cannot be identified. It records the pages opened and a few actions (opening a
        Google Maps link, using an area link in a popup, switching survey view, downloading figures as CSV) to show how the map is
        used. See the <a className="text-accent underline" href="https://datalab.unza.zm/privacy">DataLab privacy page</a>.
      </p>
      <h2 id="versions" className="scroll-mt-20 font-display text-xl font-semibold">Version history</h2>
      <p>
        What changed in the app and on the map, newest first. A numbered version is a fixed copy of the software with its own
        permanent link (DOI), so that others can cite exactly what they used. The{" "}
        <a className="text-accent underline" href={`${REPO}/commits/main`}>full list of code changes</a> is on GitHub.
      </p>
      <div className="space-y-4">
        {versions.map((v) => (
          <section key={v.name} className="rounded-xl border border-rule bg-white p-4 shadow-card">
            <h3 className="font-bold">{v.name} <span className="font-normal text-muted">· {v.date}</span></h3>
            {v.note && <p className="mt-1 text-sm text-muted">{v.note}</p>}
            {v.changes.length > 0 && (
              <dl className="mt-3 space-y-3 text-sm">
                {v.changes.map(([when, what]) => (
                  <div key={when} className="sm:flex sm:gap-4">
                    <dt className="shrink-0 font-bold sm:w-44">{when}</dt>
                    <dd>{what}</dd>
                  </div>
                ))}
              </dl>
            )}
            {v.doi && (
              <p className="mt-3 break-words text-sm">
                Cite: <a className="text-accent underline" href={`https://doi.org/${v.doi}`}>https://doi.org/{v.doi}</a>
                {v.tag && <> · <a className="text-accent underline" href={`${REPO}/tree/${v.tag}`}>code of this version</a></>}
              </p>
            )}
          </section>
        ))}
      </div>
      <h2 className="font-display text-xl font-semibold">Credits</h2>
      <p>
        Built by the <a className="text-rust underline" href="https://datalab.unza.zm">DataLab Research Group</a>,
        led by Dr Lighton Phiri. It extends a{" "}
        <a className="text-rust underline" href="https://datalab.unza.zm/publications/69">2024 undergraduate
        capstone project</a> on pothole detection and mapping. Source code:{" "}
        <a className="text-rust underline" href="https://github.com/DataLab-UNZA/code-unza25-pothole_detector">GitHub</a>, under the GNU Affero General Public License, version 3.
      </p>
      <p className="text-sm text-muted">
        Base maps © OpenStreetMap contributors and Esri. Pothole model: Samdutse/pothole-yolov8 (YOLOv8s, Hugging Face). Ward and constituency boundaries (2016–2021):{" "}
        <a className="underline" href="https://doi.org/10.34740/kaggle/dsv/18483094">Zambia Electoral Geospatial Dataset</a>, DataLab Research Group (CC BY 4.0).
      </p>
    </div>
  );
}
