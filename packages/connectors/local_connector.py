import os
import mimetypes
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
from abc import ABC, abstractmethod
from infrastructure.logging import get_logger

logger = get_logger(__name__)

class Connector(ABC):
    """Abstract base class for data connectors"""
    
    @abstractmethod
    async def discover_files(self, path: str, recursive: bool = True) -> List[str]:
        """Discover files to process"""
        pass
    
    @abstractmethod
    async def extract_content(self, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """Extract content from a file"""
        pass
    
    @property
    @abstractmethod
    def supported_extensions(self) -> List[str]:
        """List of supported file extensions"""
        pass

class LocalFileConnector(Connector):
    """Connector for local files"""
    
    def __init__(self):
        self.supported_extensions = ['.txt', '.md', '.pdf', '.docx', '.html', '.htm']
        logger.info("Initialized LocalFileConnector", extensions=self.supported_extensions)
    
    async def discover_files(self, path: str, recursive: bool = True) -> List[str]:
        """Discover files in local directory"""
        path_obj = Path(path)
        
        if not path_obj.exists():
            raise FileNotFoundError(f"Path does not exist: {path}")
        
        files = []
        
        if path_obj.is_file():
            if path_obj.suffix.lower() in self.supported_extensions:
                files.append(str(path_obj))
        elif path_obj.is_dir():
            pattern = "**/*" if recursive else "*"
            for file_path in path_obj.glob(pattern):
                if file_path.is_file() and file_path.suffix.lower() in self.supported_extensions:
                    files.append(str(file_path))
        
        logger.info("Discovered files", path=path, count=len(files), recursive=recursive)
        return files
    
    async def extract_content(self, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """Extract content from file based on type"""
        path_obj = Path(file_path)
        
        if not path_obj.exists():
            raise FileNotFoundError(f"File does not exist: {file_path}")
        
        # Get file metadata
        stat = path_obj.stat()
        mime_type, _ = mimetypes.guess_type(file_path)
        
        metadata = {
            "file_name": path_obj.name,
            "file_path": str(path_obj),
            "mime_type": mime_type,
            "size_bytes": stat.st_size,
            "created_at": stat.st_ctime,
            "modified_at": stat.st_mtime
        }
        
        # Extract content based on file type
        extension = path_obj.suffix.lower()
        
        if extension == '.txt':
            content = await self._extract_text(file_path)
        elif extension == '.md':
            content = await self._extract_markdown(file_path)
        elif extension == '.pdf':
            content = await self._extract_pdf(file_path)
        elif extension in ['.docx']:
            content = await self._extract_docx(file_path)
        elif extension in ['.html', '.htm']:
            content = await self._extract_html(file_path)
        else:
            # Fallback to text extraction
            content = await self._extract_text(file_path)
        
        logger.info("Extracted content", 
                   file=file_path, 
                   content_length=len(content),
                   mime_type=mime_type)
        
        return content, metadata
    
    async def _extract_text(self, file_path: str) -> str:
        """Extract text from plain text file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except UnicodeDecodeError:
            # Try with different encoding
            with open(file_path, 'r', encoding='latin-1') as f:
                return f.read()
    
    async def _extract_markdown(self, file_path: str) -> str:
        """Extract text from markdown file"""
        return await self._extract_text(file_path)
    
    async def _extract_pdf(self, file_path: str) -> str:
        """Extract text from PDF file"""
        try:
            import PyPDF2
            with open(file_path, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                text = ""
                for page in reader.pages:
                    text += page.extract_text() + "\n"
                return text
        except ImportError:
            logger.warning("PyPDF2 not installed, falling back to text extraction")
            return await self._extract_text(file_path)
        except Exception as e:
            logger.error("PDF extraction failed", file=file_path, error=str(e))
            return ""
    
    async def _extract_docx(self, file_path: str) -> str:
        """Extract text from DOCX file"""
        try:
            from docx import Document
            doc = Document(file_path)
            text = ""
            for paragraph in doc.paragraphs:
                text += paragraph.text + "\n"
            return text
        except ImportError:
            logger.warning("python-docx not installed, falling back to text extraction")
            return await self._extract_text(file_path)
        except Exception as e:
            logger.error("DOCX extraction failed", file=file_path, error=str(e))
            return ""
    
    async def _extract_html(self, file_path: str) -> str:
        """Extract text from HTML file"""
        try:
            from bs4 import BeautifulSoup
            with open(file_path, 'r', encoding='utf-8') as f:
                soup = BeautifulSoup(f.read(), 'html.parser')
                return soup.get_text()
        except ImportError:
            logger.warning("BeautifulSoup not installed, falling back to text extraction")
            return await self._extract_text(file_path)
        except Exception as e:
            logger.error("HTML extraction failed", file=file_path, error=str(e))
            return ""
    
    @property
    def supported_extensions(self) -> List[str]:
        return self.supported_extensions

class URLConnector(Connector):
    """Connector for web URLs"""
    
    def __init__(self):
        self.supported_extensions = ['.html', '.htm', '.txt', '.md']
        logger.info("Initialized URLConnector")
    
    async def discover_files(self, path: str, recursive: bool = True) -> List[str]:
        """For URLs, the path is the URL itself"""
        return [path] if self._is_valid_url(path) else []
    
    async def extract_content(self, file_path: str) -> Tuple[str, Dict[str, Any]]:
        """Extract content from URL"""
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                response = await client.get(file_path, timeout=30)
                response.raise_for_status()
                
                content = response.text
                metadata = {
                    "url": file_path,
                    "mime_type": response.headers.get("content-type", "text/html"),
                    "size_bytes": len(content.encode('utf-8')),
                    "status_code": response.status_code,
                    "headers": dict(response.headers)
                }
                
                # Extract text from HTML if needed
                if "text/html" in metadata["mime_type"]:
                    content = await self._extract_html_content(content)
                
                logger.info("Extracted content from URL", 
                           url=file_path, 
                           content_length=len(content))
                
                return content, metadata
                
        except Exception as e:
            logger.error("URL extraction failed", url=file_path, error=str(e))
            return "", {"url": file_path, "error": str(e)}
    
    async def _extract_html_content(self, html: str) -> str:
        """Extract text from HTML content"""
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(html, 'html.parser')
            return soup.get_text()
        except ImportError:
            logger.warning("BeautifulSoup not installed, returning raw HTML")
            return html
    
    def _is_valid_url(self, url: str) -> bool:
        """Check if string is a valid URL"""
        try:
            from urllib.parse import urlparse
            result = urlparse(url)
            return all([result.scheme, result.netloc])
        except:
            return False
    
    @property
    def supported_extensions(self) -> List[str]:
        return self.supported_extensions

class ConnectorFactory:
    """Factory for creating connectors"""
    
    @staticmethod
    def create_connector(connector_type: str) -> Connector:
        """Create connector based on type"""
        if connector_type == "local":
            return LocalFileConnector()
        elif connector_type == "url":
            return URLConnector()
        else:
            raise ValueError(f"Unknown connector type: {connector_type}")
