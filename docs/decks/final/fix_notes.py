"""Make the speaker notes print well on notes pages.

pptxgenjs writes each slide's notes as one paragraph (line breaks inside it are lost) and a notes page
13.33 in tall that the notes master isn't laid out for. This post-processor
  * sets the notes page to US Letter portrait, 7.5 x 10 in (the size the notes master is laid out for),
  * splits each note into real paragraphs at its line breaks,
  * gives the notes box the full width and height below the slide picture, and
  * picks the largest font size (12 to 9 pt) at which the note fits that box.
Usage: python fix_notes.py deck.pptx
"""
import math, re, sys, zipfile, shutil, os, html

EMU = 914400
BOX = dict(x=457200, y=4320000, cx=5943600, cy=4300000)   # 0.5 in margins; below the slide picture, above the footer
INSET_PT = 7.2 * 2                                            # default left+right / top+bottom insets (0.1 in each)

def fits(paras, pt):
    width_pt = BOX["cx"] / EMU * 72 - INSET_PT
    cpl = width_pt / (0.52 * pt)                              # average Calibri character width ~0.52 em
    lines = sum(max(1, math.ceil(len(html.unescape(p)) / cpl)) for p in paras)
    height = lines * pt * 1.2 + (len(paras) - 1) * pt * 0.5   # line spacing + space after each paragraph
    return height <= BOX["cy"] / EMU * 72 - INSET_PT

def fix_note(xml):
    m = re.search(r'(<p:sp><p:nvSpPr><p:cNvPr id="\d+" name="Notes Placeholder[^"]*"/>.*?<p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr>)<p:spPr/><p:txBody>(.*?)</p:txBody></p:sp>', xml, re.S)
    if not m:
        return xml, None
    body = m.group(2)
    text = "\n".join(t for t in re.findall(r"<a:t>(.*?)</a:t>", body, re.S))
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n", text) if p.strip()]
    pt = next((s for s in (12, 11, 10, 9) if fits(paras, s)), 9)
    sz = int(pt * 100)
    ps = "".join(f'<a:p><a:pPr><a:spcAft><a:spcPts val="{int(pt*50)}"/></a:spcAft></a:pPr><a:r><a:rPr lang="en-US" sz="{sz}" dirty="0"/><a:t>{p}</a:t></a:r></a:p>' for p in paras)
    sp = (f'{m.group(1)}<p:spPr><a:xfrm><a:off x="{BOX["x"]}" y="{BOX["y"]}"/><a:ext cx="{BOX["cx"]}" cy="{BOX["cy"]}"/></a:xfrm></p:spPr>'
          f'<p:txBody><a:bodyPr wrap="square"><a:normAutofit/></a:bodyPr><a:lstStyle/>{ps}</p:txBody></p:sp>')
    return xml[:m.start()] + sp + xml[m.end():], (pt, len(paras))

def main(path):
    tmp = path + ".tmp"
    report = {}
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "ppt/presentation.xml":
                data = re.sub(rb'<p:notesSz cx="\d+" cy="\d+"/>', b'<p:notesSz cx="6858000" cy="9144000"/>', data)
            elif re.fullmatch(r"ppt/notesSlides/notesSlide\d+\.xml", item.filename):
                xml, info = fix_note(data.decode("utf-8"))
                data = xml.encode("utf-8")
                report[int(re.search(r"(\d+)", item.filename.split("/")[-1]).group(1))] = info
            zout.writestr(item, data)
    shutil.move(tmp, path)
    return report

if __name__ == "__main__":
    r = main(sys.argv[1])
    print({k: r[k] for k in sorted(r)})
