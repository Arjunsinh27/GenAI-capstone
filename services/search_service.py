"""
Azure AI Search service
Handles all search operations: vector search, filtering, aggregations
"""
import logging
from typing import List, Dict, Optional, Any
from datetime import datetime, timezone

from azure.search.documents import SearchClient
from azure.core.credentials import AzureKeyCredential
from azure.search.documents.models import VectorizedQuery

logger = logging.getLogger(__name__)


class SearchService:
    """Azure AI Search operations wrapper"""
    
    def __init__(
        self,
        search_endpoint: str,
        search_key: str,
        sensor_index: str,
        manuals_index: str
    ):
        """
        Initialize search service
        
        Args:
            search_endpoint: Azure AI Search endpoint URL
            search_key: Admin API key
            sensor_index: Name of sensor data index
            manuals_index: Name of manuals index
        """
        self.search_endpoint = search_endpoint
        self.credential = AzureKeyCredential(search_key)
        self.sensor_index = sensor_index
        self.manuals_index = manuals_index
        
        logger.info(f"Search service initialized")
        logger.info(f"  Sensor index: {sensor_index}")
        logger.info(f"  Manuals index: {manuals_index}")
    
    def _get_sensor_client(self) -> SearchClient:
        """Get sensor data search client"""
        return SearchClient(
            endpoint=self.search_endpoint,
            index_name=self.sensor_index,
            credential=self.credential
        )
    
    def _get_manuals_client(self) -> SearchClient:
        """Get manuals search client"""
        return SearchClient(
            endpoint=self.search_endpoint,
            index_name=self.manuals_index,
            credential=self.credential
        )
    
    def hybrid_search(
        self,
        query: str,
        query_vector: List[float],
        top_k: int = 5
    ) -> Dict[str, List[Dict]]:
        """
        Hybrid search: Combines semantic (vector) + keyword search
        Searches both sensor data and manuals
        
        Args:
            query: Text query
            query_vector: Embedding vector for semantic search
            top_k: Number of results to return
            
        Returns:
            Dictionary with 'sensor_data' and 'manuals' results
        """
        vector_query = VectorizedQuery(
            vector=query_vector,
            k_nearest_neighbors=top_k,
            fields="contentVector"
        )
        
        results = {"sensor_data": [], "manuals": []}
        
        # Search sensor data
        try:
            sensor_client = self._get_sensor_client()
            sensor_results = sensor_client.search(
                search_text=query,
                vector_queries=[vector_query],
                top=top_k
            )
            
            for result in sensor_results:
                results["sensor_data"].append({
                    "machine_id": result.get("machine_id"),
                    "timestamp": result.get("timestamp"),
                    "temperature": result.get("temperature"),
                    "vibration": result.get("vibration"),
                    "machine_status": result.get("machine_status"),
                    "failure_type": result.get("failure_type"),
                    "content": result.get("content"),
                    "score": result.get("@search.score", 0)
                })
        except Exception as e:
            logger.error(f"Sensor search error: {e}")
        
        # Search manuals
        try:
            manuals_client = self._get_manuals_client()
            manual_results = manuals_client.search(
                search_text=query,
                vector_queries=[vector_query],
                top=3
            )
            
            for result in manual_results:
                results["manuals"].append({
                    "filename": result.get("filename"),
                    "machine_model": result.get("machine_model"),
                    "content": result.get("content", "")[:500],
                    "page_number": result.get("page_number"),
                    "score": result.get("@search.score", 0)
                })
        except Exception as e:
            logger.error(f"Manual search error: {e}")
        
        logger.info(f"Hybrid search returned {len(results['sensor_data'])} sensor records, {len(results['manuals'])} manual pages")
        return results
    
    def get_all_anomalies(
        self,
        time_range: str = "today",
        machine_id: Optional[str] = None
    ) -> List[Dict]:
        """
        Get ALL anomalies (not top-k) - uses filtering
        
        Args:
            time_range: Time filter ('today', 'this_week', 'all')
            machine_id: Optional machine ID filter
            
        Returns:
            List of anomaly records
        """
        try:
            client = self._get_sensor_client()
            
            # Build filter
            filter_parts = ["anomaly_flag eq 1"]
            
            if machine_id:
                filter_parts.append(f"machine_id eq '{machine_id}'")
            
            if time_range == "today":
                today = datetime.now(timezone.utc).date().isoformat()
                filter_parts.append(f"timestamp ge {today}")
            
            filter_str = " and ".join(filter_parts)
            
            results = client.search(
                search_text="*",
                filter=filter_str,
                order_by=["timestamp desc"],
                top=100
            )
            
            anomalies = []
            for result in results:
                anomalies.append({
                    "machine_id": result.get("machine_id"),
                    "timestamp": result.get("timestamp"),
                    "temperature": result.get("temperature"),
                    "vibration": result.get("vibration"),
                    "failure_type": result.get("failure_type"),
                    "maintenance_required": result.get("maintenance_required")
                })
            
            logger.info(f"Found {len(anomalies)} anomalies (filter: {filter_str})")
            return anomalies
        
        except Exception as e:
            logger.error(f"Get anomalies error: {e}")
            return []
    
    def get_latest_status(self, machine_id: str) -> Optional[Dict]:
        """
        Get LATEST status for a specific machine
        
        Args:
            machine_id: Machine identifier
            
        Returns:
            Latest sensor reading or None
        """
        try:
            client = self._get_sensor_client()
            
            results = client.search(
                search_text="*",
                filter=f"machine_id eq '{machine_id}'",
                order_by=["timestamp desc"],
                top=1
            )
            
            for result in results:
                logger.info(f"Retrieved latest status for {machine_id}")
                return {
                    "machine_id": result.get("machine_id"),
                    "timestamp": result.get("timestamp"),
                    "temperature": result.get("temperature"),
                    "vibration": result.get("vibration"),
                    "humidity": result.get("humidity"),
                    "pressure": result.get("pressure"),
                    "machine_status": result.get("machine_status"),
                    "anomaly_flag": result.get("anomaly_flag"),
                    "predicted_remaining_life": result.get("predicted_remaining_life"),
                    "maintenance_required": result.get("maintenance_required")
                }
            
            logger.warning(f"No data found for machine {machine_id}")
            return None
        
        except Exception as e:
            logger.error(f"Get status error: {e}")
            return None
    
    def get_sensor_trend(
        self,
        machine_id: str,
        metric: str,
        hours: int = 24
    ) -> Dict[str, Any]:
        """
        Get time-series data for charts
        
        Args:
            machine_id: Machine identifier
            metric: Sensor metric name
            hours: Number of hours of historical data
            
        Returns:
            Time-series data dictionary
        """
        try:
            client = self._get_sensor_client()
            
            results = client.search(
                search_text="*",
                filter=f"machine_id eq '{machine_id}'",
                order_by=["timestamp desc"],
                top=hours
            )
            
            data_points = []
            for result in results:
                data_points.append({
                    "timestamp": result.get("timestamp"),
                    "value": result.get(metric, 0)
                })
            
            # Reverse to chronological order
            data_points.reverse()
            
            logger.info(f"Retrieved {len(data_points)} data points for {machine_id}/{metric}")
            
            return {
                "machine_id": machine_id,
                "metric": metric,
                "data": data_points
            }
        
        except Exception as e:
            logger.error(f"Get trend error: {e}")
            return {"machine_id": machine_id, "metric": metric, "data": []}