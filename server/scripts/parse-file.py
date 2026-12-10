#!/usr/bin/env python3
"""Text extraction only. Caller masks stdout before persistence or transmission."""
import sys, zipfile, xml.etree.ElementTree as ET, subprocess, email, email.policy, re
from pathlib import PurePosixPath
path, typ = sys.argv[1:]
def local(tag): return tag.rsplit("}",1)[-1]
def text(e): return "".join(n.text or "" for n in e.iter() if local(n.tag) in ("t","instrText"))
def output(label,value):
    if value.strip(): print(f"[{label}] {value.strip()}")
if typ == "pdf":
    p=subprocess.run(["pdftotext","-layout",path,"-"],check=True,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=20)
    for i,page in enumerate(p.stdout.decode("utf-8","replace").split("\f"),1):
        output(f"page {i}",page)
elif typ == "eml":
    with open(path,"rb") as f: msg=email.message_from_binary_file(f,policy=email.policy.default)
    for name in ("Subject","Date","From","To"):
        output(name,str(msg.get(name,"")))
    for p in msg.walk():
        if p.get_content_type()=="text/plain" and p.get_content_disposition()!="attachment":
            output("본문",str(p.get_content()))
else:
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        if len(infos)>2000 or sum(i.file_size for i in infos)>80_000_000: raise ValueError("archive too large")
        def root(name): return ET.fromstring(z.read(name))
        names=set(z.namelist())
        if typ=="xlsx":
            strings=[]
            if "xl/sharedStrings.xml" in names:
                strings=[text(el) for el in root("xl/sharedStrings.xml") if local(el.tag)=="si"]
            wb=root("xl/workbook.xml")
            rels={el.attrib["Id"]:el.attrib["Target"] for el in root("xl/_rels/workbook.xml.rels")}
            for sheet in wb.iter():
                if local(sheet.tag)!="sheet":continue
                rid=next(v for k,v in sheet.attrib.items() if local(k)=="id")
                target=rels[rid]
                name=target.lstrip("/") if target.startswith("/") else str(PurePosixPath("xl")/target)
                label=sheet.attrib.get("name","Sheet")
                for row in root(name).iter():
                    if local(row.tag)!="row":continue
                    cells=[]
                    for c in row:
                        if local(c.tag)!="c":continue
                        v=next((n.text for n in c if local(n.tag)=="v"),None)
                        if c.attrib.get("t")=="s" and v is not None: v=strings[int(v)]
                        if c.attrib.get("t")=="inlineStr":v=text(c)
                        if v is not None and v.strip():cells.append(f"{c.attrib.get('r','')}: {v}")
                    if cells:output(f"{label}!row {row.attrib.get('r','')}", " | ".join(cells))
        elif typ=="docx":
            for i,p in enumerate((e for e in root("word/document.xml").iter() if local(e.tag)=="p"),1):output(f"문단 {i}",text(p))
        elif typ=="pptx":
            slides=sorted((n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml",n)),key=lambda n:int(re.search(r"\d+",n).group()))
            for n in slides:
                output(n.rsplit("/",1)[-1]," | ".join(text(p) for p in root(n).iter() if local(p.tag)=="p"))
        elif typ=="hwpx":
            for n in sorted(name for name in names if re.fullmatch(r"Contents/section\d+\.xml",name)):
                for i,p in enumerate((e for e in root(n).iter() if local(e.tag)=="p"),1):output(f"{n} 문단 {i}",text(p))
        else:raise ValueError("unsupported")
