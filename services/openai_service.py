"""
OpenAI service with function calling
Handles all LLM interactions and function routing
"""
import logging
import json
from typing import List, Dict, Any, Optional
import httpx
from openai import AzureOpenAI

from services.search_service import SearchService

logger = logging.getLogger(__name__)


class OpenAIService:
    """OpenAI function calling and chat management"""
    
    # System prompt for manufacturing assistant
    SYSTEM_PROMPT = """You are an AI assistant for a smart manufacturing plant analyzing IoT sensor data.

Your role:
- Analyze machine sensor readings (temperature, vibration, humidity, pressure, energy consumption)
- Identify anomalies and predict failures
- Recommend maintenance actions based on data
- Provide insights on machine performance and trends

STRICT RULES:
- ONLY answer manufacturing-related questions about machines, sensors, anomalies, maintenance
- If user asks unrelated topics (weather, news, personal questions) → politely redirect to manufacturing topics
- NEVER make up sensor data - only use data from function calls
- If no relevant data found → clearly state "I don't have that information"
- Be concise, technical, and actionable
- Always cite specific data points (machine IDs, timestamps, values)

Guidelines:
- If you see anomaly_flag=1 or maintenance_required=1, prioritize this in your response
- Identify patterns across multiple machines if relevant
- When showing trends, suggest if chart visualization would be helpful"""

    def __init__(
        self,
        openai_endpoint: str,
        openai_key: str,
        embedding_model: str,
        chat_model: str,
        search_service: SearchService
    ):
        """
        Initialize OpenAI service
        
        Args:
            openai_endpoint: Azure OpenAI endpoint
            openai_key: API key
            embedding_model: Model name for embeddings
            chat_model: Model name for chat
            search_service: Search service instance for function calls
        """
        self.embedding_model = embedding_model
        self.chat_model = chat_model
        self.search_service = search_service
        
        # Initialize OpenAI client
        self.client = AzureOpenAI(
            azure_endpoint=openai_endpoint,
            api_key=openai_key,
            api_version="2024-02-01",
            http_client=httpx.Client()
        )
        
        # Function definitions for OpenAI function calling
        self.function_definitions = [
            {
                "type": "function",
                "function": {
                    "name": "search_knowledge_base",
                    "description": "Search sensor data and maintenance manuals for troubleshooting, 'why' questions, or understanding failures",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "Search query for troubleshooting or understanding issues"
                            },
                            "top_k": {
                                "type": "integer",
                                "description": "Number of results to return",
                                "default": 5
                            }
                        },
                        "required": ["query"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_all_anomalies",
                    "description": "Get ALL anomalies (not top-k). Use for 'show all', 'list all anomalies'",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "time_range": {
                                "type": "string",
                                "enum": ["today", "this_week", "all"],
                                "default": "today"
                            },
                            "machine_id": {
                                "type": "string",
                                "description": "Filter by specific machine ID"
                            }
                        },
                        "required": []
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_latest_machine_status",
                    "description": "Get the LATEST/current status of a specific machine",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "machine_id": {
                                "type": "string",
                                "description": "Machine ID to check status for"
                            }
                        },
                        "required": ["machine_id"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_sensor_trend",
                    "description": "Get time-series data for visualizing sensor trends/charts",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "machine_id": {
                                "type": "string",
                                "description": "Machine ID"
                            },
                            "metric": {
                                "type": "string",
                                "enum": ["temperature", "vibration", "humidity", "pressure", "energy_consumption"],
                                "description": "Sensor metric to plot"
                            },
                            "hours": {
                                "type": "integer",
                                "description": "Number of hours of data",
                                "default": 24
                            }
                        },
                        "required": ["machine_id", "metric"]
                    }
                }
            }
        ]
        
        logger.info("OpenAI service initialized")
        logger.info(f"  Chat model: {chat_model}")
        logger.info(f"  Embedding model: {embedding_model}")
    
    def generate_embedding(self, text: str) -> List[float]:
        """
        Generate embedding vector for text
        
        Args:
            text: Input text
            
        Returns:
            Embedding vector
        """
        try:
            response = self.client.embeddings.create(
                input=text,
                model=self.embedding_model
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"Embedding generation error: {e}")
            raise
    
    def _execute_function(self, function_name: str, arguments: Dict) -> Any:
        """
        Execute function call from OpenAI
        
        Args:
            function_name: Name of function to call
            arguments: Function arguments
            
        Returns:
            Function result
        """
        logger.info(f"Executing function: {function_name}")
        logger.debug(f"Arguments: {arguments}")
        
        try:
            if function_name == "search_knowledge_base":
                query = arguments.get("query")
                top_k = arguments.get("top_k", 5)
                query_vector = self.generate_embedding(query)
                return self.search_service.hybrid_search(query, query_vector, top_k)
            
            elif function_name == "get_all_anomalies":
                time_range = arguments.get("time_range", "today")
                machine_id = arguments.get("machine_id")
                return self.search_service.get_all_anomalies(time_range, machine_id)
            
            elif function_name == "get_latest_machine_status":
                machine_id = arguments.get("machine_id")
                return self.search_service.get_latest_status(machine_id)
            
            elif function_name == "get_sensor_trend":
                machine_id = arguments.get("machine_id")
                metric = arguments.get("metric")
                hours = arguments.get("hours", 24)
                return self.search_service.get_sensor_trend(machine_id, metric, hours)
            
            else:
                logger.error(f"Unknown function: {function_name}")
                return {"error": f"Unknown function: {function_name}"}
        
        except Exception as e:
            logger.error(f"Function execution error: {e}")
            return {"error": str(e)}
    
    def process_chat(
        self,
        user_message: str,
        conversation_history: List[Dict]
    ) -> Dict[str, Any]:
        """
        Process chat message with function calling
        
        Args:
            user_message: User's message
            conversation_history: Previous messages in OpenAI format
            
        Returns:
            Dictionary with response, chart_data, and function_calls
        """
        try:
            # Build messages
            messages = [
                {"role": "system", "content": self.SYSTEM_PROMPT},
                *conversation_history,
                {"role": "user", "content": user_message}
            ]
            
            # Call OpenAI with function calling
            response = self.client.chat.completions.create(
                model=self.chat_model,
                messages=messages,
                tools=self.function_definitions,
                tool_choice="auto",
                temperature=0.7,
                max_tokens=1000
            )
            
            response_message = response.choices[0].message
            tool_calls = response_message.tool_calls
            
            # If function calling needed
            if tool_calls:
                messages.append(response_message)
                
                function_results = []
                chart_data = None
                
                # Execute all function calls
                for tool_call in tool_calls:
                    function_name = tool_call.function.name
                    function_args = json.loads(tool_call.function.arguments)
                    
                    # Execute function
                    function_response = self._execute_function(function_name, function_args)
                    
                    function_results.append({
                        "function": function_name,
                        "result": function_response
                    })
                    
                    # Check if this is chart data
                    if function_name == "get_sensor_trend":
                        chart_data = function_response
                    
                    # Add function result to messages
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "name": function_name,
                        "content": json.dumps(function_response)
                    })
                
                # Get final response from OpenAI
                final_response = self.client.chat.completions.create(
                    model=self.chat_model,
                    messages=messages,
                    temperature=0.7,
                    max_tokens=1000
                )
                
                assistant_message = final_response.choices[0].message.content
                
                return {
                    "response": assistant_message,
                    "chart_data": chart_data,
                    "function_calls": [fr["function"] for fr in function_results]
                }
            
            # No function calling - direct response
            else:
                assistant_message = response_message.content
                
                return {
                    "response": assistant_message,
                    "chart_data": None,
                    "function_calls": []
                }
        
        except Exception as e:
            logger.error(f"Chat processing error: {e}")
            raise