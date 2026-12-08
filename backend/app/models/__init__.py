"""SQLAlchemy 2.x model registry exporting Base and all 13 domain models."""

from app.db.base import Base
from app.models.document_chunk import DocumentChunk
from app.models.estimate import Estimate
from app.models.inspection import Inspection
from app.models.inspection_image import InspectionImage
from app.models.knowledge_document import KnowledgeDocument
from app.models.material import Material
from app.models.material_price import MaterialPrice
from app.models.measurement import Measurement
from app.models.pothole import Pothole
from app.models.project import Project
from app.models.report import Report
from app.models.road import Road
from app.models.user import User

__all__ = [
    "Base",
    "DocumentChunk",
    "Estimate",
    "Inspection",
    "InspectionImage",
    "KnowledgeDocument",
    "Material",
    "MaterialPrice",
    "Measurement",
    "Pothole",
    "Project",
    "Report",
    "Road",
    "User",
]
