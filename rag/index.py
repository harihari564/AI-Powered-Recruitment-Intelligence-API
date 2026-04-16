
import os, json, re, argparse, shutil
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()

from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma

BASE = Path(__file__).parent.parent
DATA = BASE / "assessment-data"
CV_DIR = DATA / "cvs"
JD_DIR = DATA / "jds"
RUB_DIR = DATA / "rubrics"
SYN_FILE = DATA / "skills_synonyms.json"
CHROMA_DIR = str(BASE / "chroma_data")
CV_COL = "cv_chunks"
JD_COL = "jd_chunks"

def get_emb():
    return HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")

def get_cv_store():
    return Chroma(collection_name=CV_COL, embedding_function=get_emb(), persist_directory=CHROMA_DIR)

def get_jd_store():
    return Chroma(collection_name=JD_COL, embedding_function=get_emb(), persist_directory=CHROMA_DIR)


with open(SYN_FILE) as f:
    raw_syn = json.load(f)
SYN_MAP = {alias.lower(): canon for canon, aliases in raw_syn.items() for alias in aliases}

SECTION_HEADERS = {
    "experience": ["work experience","experience","employment","professional experience","career history","work history"],
    "education":  ["education","academic background","qualifications","academic qualifications"],
    "skills":     ["skills","technical skills","core skills","competencies","technologies","tools"],
    "projects":   ["projects","personal projects","key projects","academic projects","portfolio"],
}

JD_HEADERS = {
    "ABOUT_ROLE":       ["about the role","about us","the role","overview"],
    "RESPONSIBILITIES": ["responsibilities","what you will do","key responsibilities","duties"],
    "ESSENTIAL_SKILLS": ["essential","required","must have","requirements","automatic disqualifiers"],
    "DESIRABLE_SKILLS": ["desirable","nice to have","preferred","bonus"],
}

def detect_section(line):
    low = line.strip().lower()
    for sec, headers in SECTION_HEADERS.items():
        if any(low == h or low.startswith(h) for h in headers):
            return sec
    return None

def detect_jd_section(line):
    low = line.strip().lower()
    for sec, headers in JD_HEADERS.items():
        if any(low == h or low.startswith(h) for h in headers):
            return sec
    return None

def split_into_sections(text, detector):
    lines = text.split("\n")
    sections = {}
    cur = "other"
    buf = []
    for line in lines:
        sec = detector(line)
        if sec:
            if buf: sections[cur] = sections.get(cur,"") + "\n".join(buf)
            cur = sec; buf = []
        else:
            buf.append(line)
    if buf: sections[cur] = sections.get(cur,"") + "\n".join(buf)
    return {k:v.strip() for k,v in sections.items() if v.strip()}

def est_years(text):
    total = 0
    for s,e in re.findall(r'(20\d\d)\s*[–\-—]\s*(20\d\d|present|current)', text.lower()):
        total += max(0, (2024 if e in ("present","current") else int(e)) - int(s))
    return min(total, 20)

def edu_level(text):
    t = text.lower()
    if any(w in t for w in ["msc","mba","master","phd","doctorate"]): return "postgraduate"
    if any(w in t for w in ["bsc","ba ","beng","b.tech","bachelor","degree","graduate"]): return "graduate"
    return "other"

def extract_skills(text):
    found = []
    for alias, canon in SYN_MAP.items():
        if alias in text.lower() and canon not in found:
            found.append(canon)
    return found[:15]

def load_pdf_text(path):
    loader = PyPDFLoader(str(path))
    pages = loader.load()
    return "\n".join(p.page_content for p in pages)

def index_all_cvs():
    
    db = get_cv_store()
    try: db.delete_collection()
    except: pass
    db = get_cv_store()

    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=60)
    cv_files = sorted(CV_DIR.glob("*.pdf"))
    total = 0
    print(f"\nIndexing {len(cv_files)} CVs...")

    for cv_path in cv_files:
        fname = cv_path.name
        parts = fname.replace("_CV.pdf","").split("_")
        cid = parts[0]
        cname = " ".join(parts[1:])

        text = load_pdf_text(cv_path)
        sections = split_into_sections(text, detect_section)
        yrs = est_years(text)
        edu = edu_level(text)

        
        role = "Unknown"
        for r in ["Junior Software Engineer","Data Analyst","DevOps Engineer","Business Analyst","Graduate UX Designer"]:
            if r.lower() in text.lower(): role = r; break

        chunks = []; ids = []; metas = []
        idx = 0
        for sec_type, sec_text in sections.items():
            if sec_type == "other": continue
            parts_text = splitter.split_text(sec_text) if len(sec_text) > 600 else [sec_text]
            for chunk in parts_text:
                if not chunk.strip(): continue
                chunks.append(chunk)
                ids.append(f"{cid}_{sec_type}_{idx}")
                metas.append({
                    "candidate_id": cid,
                    "candidate_name": cname,
                    "role_applied": role,
                    "section_type": sec_type,
                    "source_file": fname,
                    "years_experience": yrs,
                    "education_level": edu,
                    "skills_mentioned": json.dumps(extract_skills(chunk)),
                })
                idx += 1

        if chunks:
            db.add_texts(texts=chunks, metadatas=metas, ids=ids)
            total += len(chunks)
            print(f"  {fname}: {len(chunks)} chunks | role={role} | yrs={yrs} | secs={list(sections.keys())}")
        else:
            print(f"  WARNING: no chunks from {fname}")

    print(f"\n=== Done: {len(cv_files)} CVs, {total} total chunks ===")
    return db

def index_all_jds():
    db = get_jd_store()
    try: db.delete_collection()
    except: pass
    db = get_jd_store()

    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=60)
    jd_files = sorted(JD_DIR.glob("*.pdf"))
    total = 0
    print(f"\nIndexing {len(jd_files)} JDs...")

    for jd_path in jd_files:
        fname = jd_path.name
        parts = fname.replace(".pdf","").split("_")
        jd_id = parts[0]
        role_title = " ".join(parts[1:])

        text = load_pdf_text(jd_path)
        sections = split_into_sections(text, detect_jd_section)

        rub_file = RUB_DIR / f"{role_title}_rubric.json"
        rubric_str = open(rub_file).read() if rub_file.exists() else ""

        chunks = []; ids = []; metas = []
        idx = 0
        for sec_type, sec_text in sections.items():
            parts_text = splitter.split_text(sec_text) if len(sec_text) > 600 else [sec_text]
            for chunk in parts_text:
                if not chunk.strip(): continue
                chunks.append(chunk)
                ids.append(f"{jd_id}_{sec_type}_{idx}")
                metas.append({
                    "jd_id": jd_id,
                    "role_title": role_title,
                    "section_type": sec_type,
                    "rubric_json": rubric_str,
                    "source_file": fname,
                })
                idx += 1

        if chunks:
            db.add_texts(texts=chunks, metadatas=metas, ids=ids)
            total += len(chunks)
            print(f"  {fname}: {len(chunks)} chunks")

    print(f"=== Done: {len(jd_files)} JDs, {total} total chunks ===")
    return db

def reindex_candidate(cid):
    db = get_cv_store()
    ex = db.get(where={"candidate_id": cid})
    if ex and ex.get("ids"):
        db.delete(ids=ex["ids"])
        print(f"Deleted {len(ex['ids'])} old chunks for {cid}")
    files = list(CV_DIR.glob(f"{cid}_*.pdf"))
    if not files: print(f"No CV found for {cid}"); return
    # re-use index logic for single file
    fname = files[0].name
    parts = fname.replace("_CV.pdf","").split("_")
    cname = " ".join(parts[1:])
    text = load_pdf_text(files[0])
    sections = split_into_sections(text, detect_section)
    yrs = est_years(text); edu = edu_level(text)
    role = "Unknown"
    for r in ["Junior Software Engineer","Data Analyst","DevOps Engineer","Business Analyst","Graduate UX Designer"]:
        if r.lower() in text.lower(): role = r; break
    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=60)
    chunks=[]; ids=[]; metas=[]; idx=0
    for sec_type, sec_text in sections.items():
        if sec_type == "other": continue
        for chunk in (splitter.split_text(sec_text) if len(sec_text)>600 else [sec_text]):
            if not chunk.strip(): continue
            chunks.append(chunk); ids.append(f"{cid}_{sec_type}_{idx}")
            metas.append({"candidate_id":cid,"candidate_name":cname,"role_applied":role,"section_type":sec_type,"source_file":fname,"years_experience":yrs,"education_level":edu,"skills_mentioned":json.dumps(extract_skills(chunk))})
            idx+=1
    if chunks:
        db.add_texts(texts=chunks, metadatas=metas, ids=ids)
        print(f"Re-indexed {cid}: {len(chunks)} chunks")

def run_probes(db):
    probes = [
        "Python developer with AWS experience",
        "recent graduate data science degree",
        "project management agile",
        "JavaScript React frontend developer",
        "DevOps Docker Kubernetes cloud",
    ]
    passed = 0
    print("\n=== Self-Test Probes ===")
    for q in probes:
        results = db.similarity_search_with_relevance_scores(q, k=3)
        if results:
            doc, score = results[0]
            ok = score > 0.25; passed += int(ok)
            print(f"  {q[:45]}: {doc.metadata.get('candidate_name','?')} score={score:.3f} {'OK' if ok else 'LOW'}")
        else:
            print(f"  {q[:45]}: NO RESULTS")
    print(f"Probes passed: {passed}/5")
    return passed

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--candidate", type=str)
    ap.add_argument("--jds", action="store_true")
    args = ap.parse_args()

    if args.all:
        cv_db = index_all_cvs()
        index_all_jds()
        run_probes(cv_db)
    elif args.candidate:
        reindex_candidate(args.candidate)
        run_probes(get_cv_store())
    elif args.jds:
        index_all_jds()
    else:
        print("Use --all, --candidate <id>, or --jds")
