/** Version history shown on the About page, newest first. Add an entry for every numbered release;
 *  between releases, put visible changes under an entry without a number (HOWTO, section 40). */
export type Version = { name: string; date: string; doi?: string; tag?: string; note?: string; changes: [string, string][] };

export const REPO = "https://github.com/DataLab-UNZA/code-unza25-pothole_detector";

export const versions: Version[] = [
  {
    name: "Version 2.1.0",
    date: "January 1, 2027",
    doi: "10.5281/zenodo.25869885",
    tag: "v2.1.0",
    note: "Corrected positions, and the original image behind every marker.",
    changes: [["January 1, 2027", "Corrected positions: 1,252 of the 17,674 stored markers moved, 427 of them by more than 30 metres and 84 by more than 1 kilometre. In nearly all cases the software had misread the GPS text, and the text was read again from the full-size videos. For 8 markers the GPS of the dashcam itself was wrong, and their position is now an estimate. The project lead compared 140 of these readings with the pictures. The GPS text under each photo is now sharp enough to read, and the false spikes are gone from the green route lines."],
      ["January 1, 2027", "Each marker now has a link to its whole original image, with number plates, faces and heads blurred where they were found. The About page links to the research paper and to a demo of the labelling tool."],
      ["December 31, 2026", "Each marker now shows the GPS text from its original image under the photo, so that anyone can compare it with the position the app read. New trips are read with a program made for this text, which misreads far fewer digits."],
      ["December 24, 2026", "This version history was added. The privacy text now says how the photos were checked: all of them by software, and all 581 blurred photos and 300 others by the project lead."]],
  },
  {
    name: "Version 2.0.0",
    date: "December 24, 2026",
    doi: "10.5281/zenodo.25592672",
    tag: "v2.0.0",
    note: "The first numbered release. The app was rebuilt in December 2026 and changed in these steps:",
    changes: [
      ["December 24, 2026", "A photo filter hides markers whose photo shows no road damage. With 87 markers on vehicles also hidden, the map went from 16,078 to 9,514 markers. This page now says how many markers are real, and Compare periods is marked as an early version. The code became open source (AGPL-3.0)."],
      ["December 23, 2026", "Number plates and faces found in the photos were blurred. Three rules now hide boxes that are almost never potholes, which took the map from 17,674 to 16,078 markers. A file with every detection, hidden ones included, can be downloaded."],
      ["December 22, 2026", "Latest survey became the starting view, and Compare periods was added. The map reached 26 survey runs, with footage from 2023, 2024 and 2026."],
      ["December 12 to 20, 2026", "New look, a Statistics page with downloads, a list of the areas with the most detections, and links to Google Maps. The offline copy became the same app as this one."],
      ["December 4 to 8, 2026", "Members of Parliament and, where councils publish them, ward councillors were added for each place."],
      ["December 3, 2026", "First public version of the Road Condition Monitor: one map for all trips, a phone layout, and the province, district, constituency and ward of each marker."],
    ],
  },
  {
    name: "Version 1",
    date: "2024",
    note: "The prototype from the undergraduate capstone project listed under Credits. It had no numbered release.",
    changes: [],
  },
];
