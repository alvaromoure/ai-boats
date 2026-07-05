from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ai_boats.database import get_db
from ai_boats.schemas import AvailabilityQuery, AvailabilityResult
from ai_boats.services.availability import check_availability

router = APIRouter()


@router.post("/availability", response_model=list[AvailabilityResult])
async def get_availability(query: AvailabilityQuery, db: AsyncSession = Depends(get_db)):
    return await check_availability(db, query)
