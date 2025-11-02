from fastapi import FastAPI, APIRouter, UploadFile, File, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
import uuid
from datetime import datetime, timezone
import json
import tempfile
from emergentintegrations.llm.chat import LlmChat, UserMessage, FileContentWithMimeType

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ.get('MONGO_URL', 'mongodb://localhost:27017')
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ.get('DB_NAME', 'test_database')]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Define Models
class Order(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    property_name: Optional[str] = None
    location: Optional[str] = None
    object_info: Optional[str] = None
    contact_person: Optional[str] = None
    job_description: Optional[str] = None
    billing_address: Optional[str] = None
    total_amount: Optional[str] = None
    order_number: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    filename: Optional[str] = None

class OrderCreate(BaseModel):
    property_name: Optional[str] = None
    location: Optional[str] = None
    object_info: Optional[str] = None
    contact_person: Optional[str] = None
    job_description: Optional[str] = None
    billing_address: Optional[str] = None
    total_amount: Optional[str] = None
    order_number: Optional[str] = None
    filename: Optional[str] = None

# Add your routes to the router instead of directly to app
@api_router.get("/")
async def root():
    return {"message": "Order Extraction System API"}

@api_router.post("/extract-order", response_model=Order)
async def extract_order(file: UploadFile = File(...)):
    """Extract order information from uploaded PDF file"""
    try:
        # Validate file type
        if not file.filename.lower().endswith('.pdf'):
            raise HTTPException(status_code=400, detail="Only PDF files are supported")
        
        # Save uploaded file temporarily
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp_file:
            content = await file.read()
            temp_file.write(content)
            temp_file_path = temp_file.name
        
        try:
            # Initialize LLM Chat with Gemini (supports file attachments)
            api_key = os.environ.get('EMERGENT_LLM_KEY')
            if not api_key:
                raise HTTPException(status_code=500, detail="API key not configured")
            
            chat = LlmChat(
                api_key=api_key,
                session_id=f"order-extraction-{uuid.uuid4()}",
                system_message="You are an assistant that extracts structured information from job order documents. Extract all relevant details and return them in JSON format."
            ).with_model("gemini", "gemini-2.0-flash")
            
            # Create file content object
            pdf_file = FileContentWithMimeType(
                file_path=temp_file_path,
                mime_type="application/pdf"
            )
            
            # Create extraction prompt
            extraction_prompt = """Please extract the following information from this job order document and return it in JSON format:

{
  "property_name": "property name or address",
  "location": "location or city",
  "object_info": "building/unit information",
  "contact_person": "contact person name and details",
  "job_description": "description of the work to be done",
  "billing_address": "billing address",
  "total_amount": "total amount or cost limit",
  "order_number": "order number or reference number"
}

If any field is not found in the document, use null for that field. Return ONLY the JSON object, no additional text."""
            
            # Send message with file
            user_message = UserMessage(
                text=extraction_prompt,
                file_contents=[pdf_file]
            )
            
            response = await chat.send_message(user_message)
            
            # Parse the response
            response_text = response.strip()
            # Remove markdown code blocks if present
            if response_text.startswith('```'):
                response_text = response_text.split('```')[1]
                if response_text.startswith('json'):
                    response_text = response_text[4:]
                response_text = response_text.strip()
            
            extracted_data = json.loads(response_text)
            
            # Create order object
            order_data = OrderCreate(
                property_name=extracted_data.get('property_name'),
                location=extracted_data.get('location'),
                object_info=extracted_data.get('object_info'),
                contact_person=extracted_data.get('contact_person'),
                job_description=extracted_data.get('job_description'),
                billing_address=extracted_data.get('billing_address'),
                total_amount=extracted_data.get('total_amount'),
                order_number=extracted_data.get('order_number'),
                filename=file.filename
            )
            
            order_obj = Order(**order_data.model_dump())
            
            # Convert to dict and serialize datetime to ISO string for MongoDB
            doc = order_obj.model_dump()
            doc['created_at'] = doc['created_at'].isoformat()
            
            # Save to MongoDB
            await db.orders.insert_one(doc)
            
            return order_obj
            
        finally:
            # Clean up temporary file
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
    
    except HTTPException:
        # Re-raise HTTPException as-is (don't convert to 500)
        raise
    except json.JSONDecodeError as e:
        logging.error(f"Failed to parse JSON response: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to parse extracted data: {str(e)}")
    except Exception as e:
        logging.error(f"Error extracting order: {e}")
        raise HTTPException(status_code=500, detail=f"Error extracting order: {str(e)}")

@api_router.get("/orders", response_model=List[Order])
async def get_orders():
    """Get all extracted orders"""
    try:
        # Exclude MongoDB's _id field from the query results
        orders = await db.orders.find({}, {"_id": 0}).sort("created_at", -1).to_list(1000)
        
        # Convert ISO string timestamps back to datetime objects
        for order in orders:
            if isinstance(order.get('created_at'), str):
                order['created_at'] = datetime.fromisoformat(order['created_at'])
        
        return orders
    except Exception as e:
        logging.error(f"Error fetching orders: {e}")
        raise HTTPException(status_code=500, detail=f"Error fetching orders: {str(e)}")

@api_router.delete("/orders/{order_id}")
async def delete_order(order_id: str):
    """Delete an order by ID"""
    try:
        result = await db.orders.delete_one({"id": order_id})
        if result.deleted_count == 0:
            raise HTTPException(status_code=404, detail="Order not found")
        return {"message": "Order deleted successfully"}
    except HTTPException:
        # Re-raise HTTPException as-is (don't convert to 500)
        raise
    except Exception as e:
        logging.error(f"Error deleting order: {e}")
        raise HTTPException(status_code=500, detail=f"Error deleting order: {str(e)}")

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()