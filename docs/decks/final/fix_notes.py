"""Make the speaker notes print well on notes pages.

pptxgenjs writes each slide's notes as one paragraph (its line breaks are lost) on a 13.33-in-tall notes page that
the notes master isn't laid out for. This post-processor
  * sets the notes page to 7.5 x 10 in portrait, the size the notes master is laid out for,
  * shrinks the slide picture to a 3-in-wide thumbnail centred at the top,
  * splits each note into real paragraphs at its line breaks,
  * puts the notes in a box centred on the page below the thumbnail, text centred vertically in it, and
  * sets the spoken script (the first paragraph) in 16 pt and the further paragraphs ("More detail", acronyms,
    glossary hints) in the largest size from 12 down to 9 pt at which the whole note fits the box.
Usage: python fix_notes.py deck.pptx
"""
import math, re, sys, zipfile, shutil, html

EMU = 914400
PAGE_W, PAGE_H = 6858000, 9144000
THUMB_W = int(3.0 * EMU); THUMB_H = THUMB_W * 9 // 16
THUMB = dict(x=(PAGE_W - THUMB_W) // 2, y=int(0.35 * EMU), cx=THUMB_W, cy=THUMB_H)
BOX = dict(x=int(0.3 * EMU), y=int(2.2 * EMU), cx=PAGE_W - 2 * int(0.3 * EMU), cy=int(7.4 * EMU))
SCRIPT_PT = 16
INSET_PT = 14.4                                   # 0.1 in on each side

def height_pt(paras, sizes):
    total = INSET_PT
    for p, pt in zip(paras, sizes):
        cpl = (BOX["cx"] / EMU * 72 - INSET_PT) / (0.52 * pt)   # average character width ~0.52 em
        total += max(1, math.ceil(len(html.unescape(p)) / cpl)) * pt * 1.2 + pt * 0.5
    return total

def para(text, pt):
    return (f'<a:p><a:pPr><a:spcAft><a:spcPts val="{int(pt * 50)}"/></a:spcAft></a:pPr>'
            f'<a:r><a:rPr lang="en-US" sz="{int(pt * 100)}" dirty="0"/><a:t>{text}</a:t></a:r></a:p>')

def fix_note(xml):
    # slide thumbnail: smaller, centred at the top
    xml = re.sub(r'(<p:ph type="sldImg"/></p:nvPr></p:nvSpPr>)<p:spPr(?:/>|>.*?</p:spPr>)',
                 lambda m: m.group(1) + f'<p:spPr><a:xfrm><a:off x="{THUMB["x"]}" y="{THUMB["y"]}"/><a:ext cx="{THUMB["cx"]}" cy="{THUMB["cy"]}"/></a:xfrm></p:spPr>',
                 xml, count=1, flags=re.S)
    m = re.search(r'(<p:sp><p:nvSpPr><p:cNvPr id="\d+" name="Notes Placeholder[^"]*"/>.*?<p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr>)<p:spPr(?:/>|>.*?</p:spPr>)<p:txBody>(.*?)</p:txBody></p:sp>', xml, re.S)
    if not m:
        return xml, None
    text = "\n".join(re.findall(r"<a:t>(.*?)</a:t>", m.group(2), re.S))
    # Exports that lose line breaks: also start a new paragraph at the notes' section labels.
    text = re.sub(r"\s+(?=(?:Background: |More detail: |Acronyms and abbreviations first used))", "\n", text)
    paras = [p.strip() for p in re.split(r"\n", text) if p.strip()]
    rest = next((s for s in (12, 11, 10, 9) if height_pt(paras, [SCRIPT_PT] + [s] * (len(paras) - 1)) <= BOX["cy"] / EMU * 72), 9)
    fits = height_pt(paras, [SCRIPT_PT] + [rest] * (len(paras) - 1)) <= BOX["cy"] / EMU * 72
    body = para(paras[0], SCRIPT_PT) + "".join(para(p, rest) for p in paras[1:])
    sp = (f'{m.group(1)}<p:spPr><a:xfrm><a:off x="{BOX["x"]}" y="{BOX["y"]}"/><a:ext cx="{BOX["cx"]}" cy="{BOX["cy"]}"/></a:xfrm></p:spPr>'
          f'<p:txBody><a:bodyPr wrap="square" anchor="ctr"><a:normAutofit/></a:bodyPr><a:lstStyle/>{body}</p:txBody></p:sp>')
    return xml[:m.start()] + sp + xml[m.end():], (rest, fits)

def main(path):
    tmp, report = path + ".tmp", {}
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "ppt/presentation.xml":
                data = re.sub(rb'<p:notesSz cx="\d+" cy="\d+"/>', f'<p:notesSz cx="{PAGE_W}" cy="{PAGE_H}"/>'.encode(), data)
            elif re.fullmatch(r"ppt/notesSlides/notesSlide\d+\.xml", item.filename):
                xml, info = fix_note(data.decode("utf-8"))
                data = xml.encode("utf-8")
                report[int(re.search(r"(\d+)\.xml$", item.filename).group(1))] = info
            zout.writestr(item, data)
    shutil.move(tmp, path)
    return report

if __name__ == "__main__":
    r = main(sys.argv[1])
    print({k: r[k] for k in sorted(r)})
