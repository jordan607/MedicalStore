import os
import shutil
import zipfile
import uuid
from fastapi import FastAPI, Request, Form, UploadFile, File, Depends
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from flask import request, redirect, url_for, flash
from werkzeug.utils import secure_filename


from app.database import engine, Base, get_db
from app.models import Person, Consultation, Bill

Base.metadata.create_all(bind=engine)

app = FastAPI()
templates = Jinja2Templates(directory="templates")

BILL_UPLOAD_DIR = "uploads/bills"
CONSULT_UPLOAD_DIR = "uploads/consultations"
os.makedirs(BILL_UPLOAD_DIR, exist_ok=True)
os.makedirs(CONSULT_UPLOAD_DIR, exist_ok=True)

@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)):
    persons = db.query(Person).all()
    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "persons": persons
    })


@app.post("/add-person")
def add_person(name: str = Form(...), relation: str = Form(...), db: Session = Depends(get_db)):
    person = Person(name=name, relation=relation)
    db.add(person)
    db.commit()
    return RedirectResponse("/", status_code=303)


@app.post("/add-consultation")
def add_consultation(
    person_id: int = Form(...),
    date: str = Form(...),
    hospital: str = Form(...),
    doctor: str = Form(...),
    disease: str = Form(...),
    notes: str = Form(""),
    db: Session = Depends(get_db)
):
    consultation = Consultation(
        person_id=person_id,
        date=date,
        hospital=hospital,
        doctor=doctor,
        disease=disease,
        notes=notes,
    )
    db.add(consultation)
    db.commit()
    return RedirectResponse("/", status_code=303)

@app.post("/upload-bill")
def upload_bill(
    person_id: int = Form(...),
    date: str = Form(...),
    disease: str = Form(...),
    amount: float = Form(...),
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db)
):

    for file in files:

        # Extract extension
        extension = file.filename.split(".")[-1]

        # Generate UUID filename
        unique_filename = f"{uuid.uuid4()}.{extension}"

        file_path = os.path.join(BILL_UPLOAD_DIR, unique_filename)

        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        bill = Bill(
            person_id=person_id,
            date=date,
            disease=disease,
            amount=amount,
            file_path=file_path
        )

        db.add(bill)

    db.commit()

    return RedirectResponse("/", status_code=303)


@app.post("/upload-consultation")
def upload_consultation(
    person_id: int = Form(...),
    date: str = Form(...),
    hospital: str = Form(...),
    doctor: str = Form(""),
    disease: str = Form(...),
    notes: str = Form(""),
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db)
):

    for file in files:

        extension = file.filename.split(".")[-1]
        unique_filename = f"{uuid.uuid4()}.{extension}"

        file_path = os.path.join(CONSULT_UPLOAD_DIR, unique_filename)

        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        consultation = Consultation(
            person_id=person_id,
            date=date,
            hospital=hospital,
            doctor=doctor,
            disease=disease,
            notes=notes,
            file_path=file_path
        )

        db.add(consultation)

    db.commit()

    return RedirectResponse("/", status_code=303)

@app.get("/generate-claim/{person_id}")
def generate_claim(person_id: int, db: Session = Depends(get_db)):

    person = db.query(Person).filter(Person.id == person_id).first()
    bills = db.query(Bill).filter(Bill.person_id == person_id).all()
    consultations = db.query(Consultation).filter(
        Consultation.person_id == person_id
    ).all()

    claim_folder = f"temp_{person.name}_claim"
    bills_folder = os.path.join(claim_folder, "Bills")
    consult_folder = os.path.join(claim_folder, "Consultations")

    os.makedirs(bills_folder, exist_ok=True)
    os.makedirs(consult_folder, exist_ok=True)

    # Copy bills safely
    for bill in bills:
        if bill.file_path and os.path.exists(bill.file_path):
            shutil.copy(bill.file_path, bills_folder)

    # Copy consultations safely
    for consult in consultations:
        if consult.file_path and os.path.exists(consult.file_path):
            shutil.copy(consult.file_path, consult_folder)

    zip_name = f"{person.name}_Claim.zip"
    zip_path = f"uploads/{zip_name}"

    with zipfile.ZipFile(zip_path, "w") as zipf:
        for root, dirs, files in os.walk(claim_folder):
            for file in files:
                full_path = os.path.join(root, file)
                zipf.write(
                    full_path,
                    os.path.relpath(full_path, claim_folder)
                )

    shutil.rmtree(claim_folder)

    return FileResponse(zip_path, filename=zip_name)


@app.get("/delete-bill/{bill_id}")
def delete_bill(bill_id: int, db: Session = Depends(get_db)):

    bill = db.query(Bill).filter(Bill.id == bill_id).first()

    if bill:
        # Delete file from disk
        if bill.file_path and os.path.exists(bill.file_path):
            os.remove(bill.file_path)

        db.delete(bill)
        db.commit()

    return RedirectResponse("/", status_code=303)

@app.get("/delete-consultation/{consult_id}")
def delete_consultation(consult_id: int, db: Session = Depends(get_db)):

    consult = db.query(Consultation).filter(
        Consultation.id == consult_id
    ).first()

    if consult:
        if consult.file_path and os.path.exists(consult.file_path):
            os.remove(consult.file_path)

        db.delete(consult)
        db.commit()

    return RedirectResponse("/", status_code=303)


@app.route("/edit/<category>/<filename>", methods=["POST"])
def edit_file(category, filename):
    base_path = os.path.join("Mother_Claim", category)
    old_path = os.path.join(base_path, filename)

    if not os.path.exists(old_path):
        flash("File not found")
        return redirect(url_for("index"))

    # 1️⃣ Rename if new name provided
    new_name = request.form.get("new_name")

    if new_name:
        new_name = secure_filename(new_name)
        new_path = os.path.join(base_path, new_name)
        os.rename(old_path, new_path)
        old_path = new_path  # update reference

    # 2️⃣ Replace file if new file uploaded
    if "new_file" in request.files:
        new_file = request.files["new_file"]
        if new_file.filename != "":
            new_file.save(old_path)

    flash("File updated successfully")
    return redirect(url_for("index"))


@app.get("/delete-person/{person_id}")
def delete_person(person_id: int, db: Session = Depends(get_db)):

    person = db.query(Person).filter(
        Person.id == person_id
    ).first()

    if person:

        # Delete consultations first
        consultations = db.query(Consultation).filter(
            Consultation.person_id == person_id
        ).all()

        for consult in consultations:
            if consult.file_path and os.path.exists(consult.file_path):
                os.remove(consult.file_path)
            db.delete(consult)

        # Delete bills
        bills = db.query(Bill).filter(
            Bill.person_id == person_id
        ).all()

        for bill in bills:
            if bill.file_path and os.path.exists(bill.file_path):
                os.remove(bill.file_path)
            db.delete(bill)

        # Delete person
        db.delete(person)
        db.commit()

    return RedirectResponse("/", status_code=303)

