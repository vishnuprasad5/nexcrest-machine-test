from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..dependencies import get_current_user
from ..schemas.tickets import ComplaintRequest, DeviceType
from ..services.predictions import load_pipeline


router = APIRouter(tags=["predictions"], dependencies=[Depends(get_current_user)])


class DevicePrediction(BaseModel):
    predicted_device: DeviceType


@router.post("/predict-device")
def predict_device(payload: ComplaintRequest) -> DevicePrediction:
    try:
        pipeline = load_pipeline()
    except FileNotFoundError as error:
        raise HTTPException(503, "Classifier is unavailable. Run the training notebook.") from error
    prediction = pipeline.predict([payload.complaint])[0]
    return DevicePrediction(predicted_device=prediction)
