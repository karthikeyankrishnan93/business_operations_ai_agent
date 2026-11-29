import os
import logging
from datetime import date
from pathlib import Path
from functools import lru_cache
from uuid import uuid5, NAMESPACE_DNS
from typing import Any
import psycopg2
import requests
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

load_dotenv()

logger = logging.getLogger(__name__)

KNOWLEDGE_PATH = Path(__file__).resolve().parent.parent / "data" / "knowledge_base"
COLLECTION = os.getenv("QDRANT_COLLECTION", "business_operations_knowledge")
MODEL_NAME = os.getenv(
    "EMBEDDING_MODEL",
    "sentence-transformers/all-MiniLM-L6-v2"
)

def query_sales_db(
    start_date: str,
    end_date: str,
    region: str | None = None
) -> dict[str, Any]:
    """Retrieve sales data using safe parameterized SQL."""

    try:
        start = date.fromisoformat(start_date)
        end = date.fromisoformat(end_date)

        if start > end:
            return {
                "success": False,
                "error": "Start date cannot be after end date."
            }

        query = """
            SELECT region, product,
                   SUM(amount) AS total_sales,
                   COUNT(*) AS transaction_count
            FROM sales
            WHERE sale_date BETWEEN %s AND %s
        """
        params: list[Any] = [start, end]

        if region:
            query += " AND LOWER(region) = LOWER(%s)"
            params.append(region)

        query += " GROUP BY region, product ORDER BY region, product"

        connection = psycopg2.connect(
            host=os.getenv("DB_HOST"),
            port=os.getenv("DB_PORT"),
            dbname=os.getenv("DB_NAME"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD")
        )

        try:
            with connection.cursor(cursor_factory=RealDictCursor) as cursor:
                cursor.execute(query, tuple(params))
                rows = cursor.fetchall()

            results = [
                {
                    "region": row["region"],
                    "product": row["product"],
                    "total_sales": float(row["total_sales"]),
                    "transaction_count": row["transaction_count"]
                }
                for row in rows
            ]

            return {
                "success": True,
                "count": len(results),
                "data": results
            }

        finally:
            connection.close()

    except ValueError as error:
        return {
            "success": False,
            "error": f"Invalid date: {error}"
        }

    except psycopg2.Error:
        logger.exception("Sales database query failed")
        return {
            "success": False,
            "error": "Unable to retrieve sales data."
        }

QUERY_SALES_DB_SCHEMA = {
    "type": "object",
    "properties": {
        "start_date": {
            "type": "string",
            "description": "Start date in YYYY-MM-DD format"
        },
        "end_date": {
            "type": "string",
            "description": "End date in YYYY-MM-DD format"
        },
        "region": {
            "type": ["string", "null"],
            "description": "Optional sales region"
        }
    },
    "required": ["start_date", "end_date"],
    "additionalProperties": False
}

QUERY_SALES_DB_RISK = "READ"

@lru_cache(maxsize=1)
def get_model():
    return SentenceTransformer(MODEL_NAME)

@lru_cache(maxsize=1)
def get_qdrant():
    return QdrantClient(
        url=os.getenv("QDRANT_URL", "http://localhost:6333")
    )

def index_knowledge_base() -> dict[str, Any]:
    """Generate embeddings and store policy documents in Qdrant."""

    try:
        files = sorted(KNOWLEDGE_PATH.glob("*.txt"))

        if not files:
            raise ValueError("No knowledge base documents found.")

        chunks = []

        for file in files:
            paragraphs = file.read_text(encoding="utf-8").split("\n\n")

            for index, paragraph in enumerate(paragraphs):
                content = paragraph.strip()

                if content:
                    chunks.append({
                        "source": file.name,
                        "content": content,
                        "chunk_index": index
                    })

        if not chunks:
            raise ValueError("No document content found.")

        model = get_model()
        client = get_qdrant()
        dimension = model.get_sentence_embedding_dimension()

        if not client.collection_exists(COLLECTION):
            client.create_collection(
                collection_name=COLLECTION,
                vectors_config=VectorParams(
                    size=dimension,
                    distance=Distance.COSINE
                )
            )

        embeddings = model.encode(
            [chunk["content"] for chunk in chunks],
            normalize_embeddings=True
        )

        points = [
            PointStruct(
                id=str(uuid5(
                    NAMESPACE_DNS,
                    f"{chunk['source']}:{chunk['chunk_index']}"
                )),
                vector=embedding.tolist(),
                payload=chunk
            )
            for chunk, embedding in zip(chunks, embeddings)
        ]

        client.upsert(
            collection_name=COLLECTION,
            points=points,
            wait=True
        )

        return {
            "success": True,
            "indexed_chunks": len(points)
        }

    except (ValueError, OSError) as error:
        return {
            "success": False,
            "error": str(error)
        }

    except Exception:
        logger.exception("Knowledge base indexing failed")
        return {
            "success": False,
            "error": "Knowledge base indexing failed."
        }

def search_knowledge_base(
    query: str,
    top_k: int = 3
) -> dict[str, Any]:
    """Search company policies using semantic retrieval."""

    try:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query cannot be empty.")

        if isinstance(top_k, bool) or not isinstance(top_k, int) or not 1 <= top_k <= 10:
            raise ValueError("top_k must be between 1 and 10.")

        client = get_qdrant()

        if not client.collection_exists(COLLECTION):
            raise ValueError("Knowledge base is not indexed.")

        embedding = get_model().encode(
            query.strip(),
            normalize_embeddings=True
        ).tolist()

        response = client.query_points(
            collection_name=COLLECTION,
            query=embedding,
            limit=top_k,
            with_payload=True
        )

        results = [
            {
                "source": point.payload["source"],
                "content": point.payload["content"],
                "relevance_score": round(float(point.score), 4)
            }
            for point in response.points
            if point.payload and point.payload.get("content")
        ]

        return {
            "success": True,
            "count": len(results),
            "results": results
        }

    except ValueError as error:
        return {
            "success": False,
            "error": str(error)
        }

    except Exception:
        logger.exception("Knowledge base search failed")
        return {
            "success": False,
            "error": "Knowledge base search failed."
        }

SEARCH_KNOWLEDGE_BASE_SCHEMA = {
    "type": "object",
    "properties": {
        "query": {
            "type": "string",
            "description": "Question about company policies"
        },
        "top_k": {
            "type": "integer",
            "description": "Number of results, between 1 and 10"
        }
    },
    "required": ["query"],
    "additionalProperties": False
}

SEARCH_KNOWLEDGE_BASE_RISK = "READ"

def draft_email(
    recipient: str,
    subject: str,
    body: str,
    send: bool = False
) -> dict[str, Any]:
    """Create an email draft with an optional simulated send."""

    try:
        recipient = recipient.strip()
        subject = subject.strip()
        body = body.strip()

        if (
            not recipient
            or "@" not in recipient
            or "." not in recipient.split("@")[-1]
        ):
            raise ValueError("Invalid email recipient.")

        if not subject or "\n" in subject or "\r" in subject:
            raise ValueError("Invalid email subject.")

        if not body:
            raise ValueError("Email body cannot be empty.")

        if not isinstance(send, bool):
            raise ValueError("Send must be true or false.")

        email_data = {
            "recipient": recipient,
            "subject": subject,
            "body": body
        }

        status = "mock_sent" if send else "drafted"

        logger.info("Email %s for %s", status, recipient)

        return {
            "success": True,
            "status": status,
            "email": email_data,
            "message": (
                "Email simulated successfully."
                if send else "Email draft created successfully."
            )
        }

    except (ValueError, AttributeError) as error:
        return {
            "success": False,
            "error": str(error)
        }

DRAFT_EMAIL_SCHEMA = {
    "type": "object",
    "properties": {
        "recipient": {"type": "string"},
        "subject": {"type": "string"},
        "body": {"type": "string"},
        "send": {"type": "boolean"}
    },
    "required": ["recipient", "subject", "body"],
    "additionalProperties": False
}

DRAFT_EMAIL_RISK = "SEND_DELETE"

MOCK_CRM_RECORDS = {
    "CUST001": {
        "name": "Arun",
        "status": "Active",
        "owner": "Sales Team",
        "notes": ""
    },
    "CUST002": {
        "name": "Priya",
        "status": "Active",
        "owner": "Support Team",
        "notes": ""
    }
}

def update_crm(
    customer_id: str,
    updates: dict[str, str]
) -> dict[str, Any]:
    """Update customer information in a mock CRM system."""

    try:
        if not isinstance(customer_id, str) or not customer_id.strip():
            raise ValueError("Customer ID cannot be empty.")

        if not isinstance(updates, dict) or not updates:
            raise ValueError("Updates cannot be empty.")

        allowed_fields = {"status", "owner", "notes"}

        if not set(updates).issubset(allowed_fields):
            raise ValueError("Invalid CRM update fields.")

        if any(
            not isinstance(value, str) or not value.strip()
            for value in updates.values()
        ):
            raise ValueError("Update values must be non-empty strings.")

        record = MOCK_CRM_RECORDS.get(customer_id.strip())

        if record is None:
            return {
                "success": False,
                "error": "Customer not found."
            }

        record.update(updates)

        logger.info("CRM record updated: %s", customer_id)

        return {
            "success": True,
            "customer_id": customer_id,
            "updated_record": record.copy(),
            "message": "CRM record updated successfully."
        }

    except (ValueError, TypeError) as error:
        return {
            "success": False,
            "error": str(error)
        }

UPDATE_CRM_SCHEMA = {
    "type": "object",
    "properties": {
        "customer_id": {
            "type": "string",
            "description": "Customer ID"
        },
        "updates": {
            "type": "object",
            "properties": {
                "status": {"type": "string"},
                "owner": {"type": "string"},
                "notes": {"type": "string"}
            },
            "additionalProperties": False
        }
    },
    "required": ["customer_id", "updates"],
    "additionalProperties": False
}

UPDATE_CRM_RISK = "WRITE"

def generate_report(
    title: str,
    data: list[dict[str, Any]]
) -> dict[str, Any]:
    """Generate a report with accurate sales breakdowns."""

    try:
        if not isinstance(title, str) or not title.strip():
            raise ValueError("Report title cannot be empty.")

        if not isinstance(data, list) or not data:
            raise ValueError("Report data cannot be empty.")

        product_sales = {}
        region_sales = {}
        total_sales = 0.0

        for item in data:
            if not isinstance(item, dict):
                raise ValueError("Invalid sales record.")

            region = item.get("region")
            product = item.get("product") or "Unspecified"

            if not isinstance(region, str) or not region.strip():
                raise ValueError("Region is required.")

            if not isinstance(product, str) or not product.strip():
                product = "Unspecified"

            amount = float(item["total_sales"])

            if amount < 0:
                raise ValueError("Sales amount cannot be negative.")

            total_sales += amount
            product_sales[product] = product_sales.get(product, 0) + amount
            region_sales[region] = region_sales.get(region, 0) + amount

        report = {
            "title": title.strip(),
            "total_records": len(data),
            "total_sales": round(total_sales, 2),
            "product_wise_sales": {
                key: round(value, 2)
                for key, value in sorted(product_sales.items())
            },
            "region_wise_sales": {
                key: round(value, 2)
                for key, value in sorted(region_sales.items())
            },
            "summary": (
                f"{len(data)} records processed. "
                f"Total sales: {total_sales:.2f}."
            )
        }

        logger.info("Business report generated: %s", title)

        return {
            "success": True,
            "report": report
        }

    except (ValueError, TypeError, KeyError, AttributeError) as error:
        return {
            "success": False,
            "error": str(error)
        }

GENERATE_REPORT_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "data": {
            "type": "array",
            "items": {"type": "object"}
        }
    },
    "required": ["title", "data"],
    "additionalProperties": False
}

GENERATE_REPORT_RISK = "WRITE"

def fetch_live_data(
    base: str = "USD",
    target: str = "INR"
) -> dict[str, Any]:
    """Fetch live exchange-rate data from a public API."""

    try:
        base = base.strip().upper()
        target = target.strip().upper()

        if not base or not target:
            raise ValueError("Currency codes cannot be empty.")

        if len(base) != 3 or len(target) != 3:
            raise ValueError("Currency codes must contain 3 letters.")

        url = f"https://api.frankfurter.dev/v2/rate/{base}/{target}"
        response = requests.get(url, timeout=10)
        response.raise_for_status()

        data = response.json()

        return {
            "success": True,
            "base": data["base"],
            "target": data["quote"],
            "rate": data["rate"],
            "date": data["date"]
        }

    except ValueError as error:
        return {"success": False, "error": str(error)}

    except requests.RequestException:
        logger.exception("Live data API request failed")
        return {
            "success": False,
            "error": "Unable to fetch live exchange rates."
        }

FETCH_LIVE_DATA_SCHEMA = {
    "type": "object",
    "properties": {
        "base": {"type": "string", "description": "Base currency code, e.g. USD"},
        "target": {"type": "string", "description": "Target currency code, e.g. INR"}
    },
    "required": ["base", "target"],
    "additionalProperties": False
}

FETCH_LIVE_DATA_RISK = "READ"