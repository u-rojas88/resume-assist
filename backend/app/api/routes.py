from flask import Blueprint, request

api_bp = Blueprint("api", __name__)


@api_bp.post("/upload/resume")
def upload_resume():
    # Accept multipart/form-data with file
    from ..parsers.extract import extract_text_from_pdf, extract_text_from_docx
    from ..db.conn import get_conn

    file = request.files.get("file")
    if not file:
        return {"error": "file required"}, 400
    data = file.read()
    filename = (file.filename or "").lower()

    if filename.endswith(".pdf"):
        text = extract_text_from_pdf(data)
    elif filename.endswith(".docx"):
        text = extract_text_from_docx(data)
    else:
        # try assuming text
        text = data.decode("utf-8", errors="ignore")

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO documents (type) VALUES ('resume') RETURNING id")
            document_id = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO versions (document_id, text, source) VALUES (%s, %s, 'user') RETURNING id",
                (document_id, text),
            )
            version_id = cur.fetchone()[0]
            cur.execute(
                "UPDATE documents SET current_version_id = %s WHERE id = %s",
                (version_id, document_id),
            )
            conn.commit()

    return {"document_id": str(document_id), "version_id": str(version_id)}


@api_bp.post("/upload/job")
def upload_job():
    from ..db.conn import get_conn

    data = request.get_json(force=True, silent=False) or {}
    text = (data.get("text") or "").strip()
    if not text:
        return {"error": "text required"}, 400

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO job_posts (text) VALUES (%s) RETURNING id", (text,))
            job_post_id = cur.fetchone()[0]
            conn.commit()
    return {"job_post_id": str(job_post_id)}


@api_bp.post("/tailor")
def tailor():
    # Synchronous basic tailoring for now
    from ..db.conn import get_conn
    from ..services.pipeline import tailor_resume

    data = request.get_json(force=True, silent=False) or {}
    resume_version_id = data.get("resume_version_id")
    job_post_id = data.get("job_post_id")
    if not resume_version_id or not job_post_id:
        return {"error": "resume_version_id and job_post_id required"}, 400

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT text FROM versions WHERE id = %s", (resume_version_id,))
            row = cur.fetchone()
            if not row:
                return {"error": "resume version not found"}, 404
            resume_text = row[0] or ""

            cur.execute("SELECT text FROM job_posts WHERE id = %s", (job_post_id,))
            row = cur.fetchone()
            if not row:
                return {"error": "job post not found"}, 404
            job_text = row[0] or ""

            result = tailor_resume(resume_text, job_text)

            # Save tailored resume
            cur.execute("INSERT INTO documents (type) VALUES ('resume') RETURNING id")
            new_resume_doc_id = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO versions (document_id, html, text, source) VALUES (%s, %s, %s, 'ai') RETURNING id",
                (new_resume_doc_id, result["resume"]["html"], result["resume"]["text"]),
            )
            new_resume_version_id = cur.fetchone()[0]
            cur.execute(
                "UPDATE documents SET current_version_id = %s WHERE id = %s",
                (new_resume_version_id, new_resume_doc_id),
            )

            # Save cover letter
            cur.execute("INSERT INTO documents (type) VALUES ('cover_letter') RETURNING id")
            cl_doc_id = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO versions (document_id, html, text, source) VALUES (%s, %s, %s, 'ai') RETURNING id",
                (cl_doc_id, result["cover_letter"]["html"], result["cover_letter"]["text"]),
            )
            cl_version_id = cur.fetchone()[0]

            # Create run record
            cur.execute(
                "INSERT INTO runs (status, resume_version_id_in, resume_version_id_out, cover_letter_version_id) VALUES ('completed', %s, %s, %s) RETURNING id",
                (resume_version_id, new_resume_version_id, cl_version_id),
            )
            run_id = cur.fetchone()[0]
            conn.commit()

    return {
        "run_id": str(run_id),
        "status": "completed",
        "resume_version_id": str(new_resume_version_id),
        "cover_letter_version_id": str(cl_version_id),
    }


@api_bp.get("/run/<run_id>/status")
def run_status(run_id: str):
    # TODO: check background job status
    return {"run_id": run_id, "status": "processing"}


@api_bp.get("/run/<run_id>/results")
def run_results(run_id: str):
    from ..db.conn import get_conn
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT resume_version_id_out, cover_letter_version_id FROM runs WHERE id = %s",
                (run_id,),
            )
            row = cur.fetchone()
            if not row:
                return {"error": "run not found"}, 404
            resume_ver, cl_ver = row
            cur.execute("SELECT html FROM versions WHERE id = %s", (resume_ver,))
            rhtml = (cur.fetchone() or [""])[0]
            cur.execute("SELECT html FROM versions WHERE id = %s", (cl_ver,))
            lhtml = (cur.fetchone() or [""])[0]
    return {
        "run_id": run_id,
        "resume": {"version_id": str(resume_ver), "html": rhtml},
        "cover_letter": {"version_id": str(cl_ver), "html": lhtml},
    }


@api_bp.post("/export/pdf")
def export_pdf():
    from ..db.conn import get_conn
    from ..services.export import render_pdf
    data = request.get_json(force=True, silent=False) or {}
    version_id = data.get("version_id")
    if not version_id:
        return {"error": "version_id required"}, 400
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT html FROM versions WHERE id = %s", (version_id,))
            row = cur.fetchone()
            if not row:
                return {"error": "version not found"}, 404
            html = row[0] or ""
    pdf_bytes, mime = render_pdf(html)
    from flask import send_file
    import io
    return send_file(
        io.BytesIO(pdf_bytes),
        mimetype=mime,
        as_attachment=True,
        download_name=f"export_{version_id}.pdf",
    )


@api_bp.post("/export/gdoc")
def export_gdoc():
    data = request.get_json(force=True, silent=True) or {}
    # TODO: create Google Doc and return URL
    return {"export_id": "exp_124", "url": "https://docs.google.com/document/d/XYZ"}
