#!/usr/bin/env python3
"""Build the arXiv source package of the paper and check that it compiles on its own.

The package holds only what arXiv needs: the .tex (with full-line comments removed, since arXiv publishes the
source), the .bbl produced by the last full build (arXiv does not run BibTeX), the .bib, elsarticle.cls,
elsarticle-harv.bst and the figures that the .tex includes; nothing else in the repository (dated draft PDFs, tmp-*
files, results, logs) can enter it, and it refuses any included file named tmp-* or carrying a draft date. The tarball is then unpacked in an empty folder and
compiled there with pdflatex (three passes; arXiv reruns until cross-references settle).

Run from the paper repository root after `latexmk -pdf` (so that the .bbl is current):
  python3 experiments/scripts-potholepaper26-arxiv_package.py [YYYYMMDD]
Output: arxiv/arxiv-potholepaper26-dashcam_pothole_mapping-<date>.tar.gz
"""
import datetime, os, re, shutil, subprocess, sys, tarfile, tempfile

STEM = 'paper-potholepaper26-dashcam_pothole_mapping'
FIXED = [STEM + '.bbl', STEM + '.bib', 'elsarticle.cls', 'elsarticle-harv.bst']


def main():
    date = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().strftime('%Y%m%d')
    tex = open(STEM + '.tex', encoding='utf-8').read()
    if os.path.getmtime(STEM + '.bbl') < os.path.getmtime(STEM + '.bib'):
        raise SystemExit('the .bbl is older than the .bib: run latexmk -pdf first')
    clean = '\n'.join(l for l in tex.splitlines() if not l.lstrip().startswith('%')) + '\n'
    figs = sorted(set(re.findall(r'\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}', clean)))
    files = FIXED + figs
    for f in files:
        if not os.path.isfile(f):
            raise SystemExit(f'missing: {f}')
        if os.path.basename(f).startswith('tmp') or re.search(r'draft-\d{8}', f):
            raise SystemExit(f'refusing to package {f}')
    os.makedirs('arxiv', exist_ok=True)
    out = f'arxiv/arxiv-potholepaper26-dashcam_pothole_mapping-{date}.tar.gz'
    with tempfile.TemporaryDirectory() as stage:
        open(os.path.join(stage, STEM + '.tex'), 'w', encoding='utf-8').write(clean)
        for f in files:
            os.makedirs(os.path.join(stage, os.path.dirname(f)), exist_ok=True)
            shutil.copy2(f, os.path.join(stage, f))
        with tarfile.open(out, 'w:gz') as t:
            for f in [STEM + '.tex'] + files:
                t.add(os.path.join(stage, f), arcname=f)
    with tempfile.TemporaryDirectory() as build:
        with tarfile.open(out) as t:
            t.extractall(build, filter='data')
        for _ in range(3):  # arXiv reruns until cross-references settle
            r = subprocess.run(['pdflatex', '-interaction=nonstopmode', '-halt-on-error', STEM + '.tex'], cwd=build,
                               capture_output=True, text=True)
            if r.returncode:
                print(r.stdout[-3000:])
                raise SystemExit('the package does not compile')
        log = open(os.path.join(build, STEM + '.log'), errors='ignore').read()
        problems = [l for l in log.splitlines() if re.search(r'undefined|Missing|not found|Rerun to get', l)]
        pages = re.search(r'Output written on .*\((\d+) pages', log).group(1)
    print(f'{out}: {len(files) + 1} files, {os.path.getsize(out) / 1e6:.1f} MB; compiles cleanly to {pages} pages'
          + (f'; WARNINGS: {problems[:5]}' if problems else '; no undefined references or missing files'))
    for f in [STEM + '.tex'] + files:
        print('  ', f)


if __name__ == '__main__':
    main()
