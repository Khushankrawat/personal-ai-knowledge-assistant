from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response as StarletteResponse
import uuid
import time
from infrastructure.database import execute_query
from infrastructure.logging import get_logger

logger = get_logger(__name__)

class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Generate request ID
        request_id = str(uuid.uuid4())
        
        # Add request ID to request state
        request.state.request_id = request_id
        
        # Log request start
        start_time = time.time()
        
        logger.info("Request started",
                   request_id=request_id,
                   method=request.method,
                   url=str(request.url),
                   client_ip=request.client.host if request.client else None)
        
        try:
            # Process request
            response = await call_next(request)
            
            # Calculate processing time
            process_time = time.time() - start_time
            
            # Log request completion
            logger.info("Request completed",
                       request_id=request_id,
                       status_code=response.status_code,
                       process_time=process_time)
            
            # Add request ID to response headers
            response.headers["X-Request-ID"] = request_id
            
            return response
            
        except Exception as e:
            # Log request error
            process_time = time.time() - start_time
            logger.error("Request failed",
                        request_id=request_id,
                        error=str(e),
                        process_time=process_time)
            
            # Re-raise the exception
            raise

# Create middleware instance
audit_middleware = AuditMiddleware
