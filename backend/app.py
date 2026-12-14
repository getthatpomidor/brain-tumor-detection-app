import io

from fastapi import FastAPI,UploadFile,File
from fastapi.middleware.cors import CORSMiddleware
from model import predict_mri,predict_ct
from preprocess import preprocess_img,preprocess_dicom
import numpy as np
import pydicom
from pydicom.errors import InvalidDicomError
from fastapi import HTTPException


app=FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "null"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class_names_mri = ['glioma', 'meningioma', 'no_tumor', 'pituitary']
class_names_ct=['healthy','tumor']

def get_dicom_modality(file_bytes):
    try:
        dataset = pydicom.dcmread(
            io.BytesIO(file_bytes),
            stop_before_pixels=True,
        )
    except InvalidDicomError as exc:
        raise HTTPException(status_code=422, detail="Invalid DICOM file") from exc

    modality = str(dataset.get("Modality", "")).strip().upper()
    if modality not in {"MR", "CT"}:
        raise HTTPException(
            status_code=422,
            detail=f"Unsupported or missing DICOM modality: {modality or 'missing'}",
        )

    return modality

@app.get("/")
def home():
    return {"status":"API running"}

@app.post("/predict/mri")
async def predict_tumor(file: UploadFile=File(...)):
    file_bytes=await file.read()

    if file.filename.lower().endswith(".dcm"):
        modality = get_dicom_modality(file_bytes)
        if modality != "MR":
            raise HTTPException(
                status_code=422,
                detail=f"This endpoint requires MR, received {modality}",
            )
        image = preprocess_dicom(file_bytes)
    else:
        image = preprocess_img(file_bytes)

    preds=predict_mri(image)[0]
    predicted_class=class_names_mri[np.argmax(preds)]
    confidence=float(np.max(preds))

    return {
        "class": predicted_class,
        "confidence": confidence,
        "probabilities": preds.tolist()
    }

@app.post("/predict/ct")
async def predict_tumor(file: UploadFile=File(...)):
    file_bytes=await file.read()

    if file.filename.lower().endswith(".dcm"):
        modality = get_dicom_modality(file_bytes)
        if modality != "CT":
            raise HTTPException(
                status_code=422,
                detail=f"This endpoint requires CT, received {modality}",
            )
        image = preprocess_dicom(file_bytes)
    else:
        image = preprocess_img(file_bytes)

    prob=predict_ct(image)[0][0].tolist()
    predicted_class=class_names_ct[int(prob >= 0.5)]
    confidence = prob if prob >= 0.5 else 1 - prob

    return {
        "class": predicted_class,
        "confidence": confidence
    }