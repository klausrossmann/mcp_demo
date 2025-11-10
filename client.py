import asyncio
from typing import Optional
from contextlib import AsyncExitStack

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import ollama
from dotenv import load_dotenv

load_dotenv()  # load environment variables from .env

class MCPClient:
    def __init__(self):
        # Initialize session and client objects
        self.session: Optional[ClientSession] = None
        self.exit_stack = AsyncExitStack()

    async def connect_to_server(self, server_script_path: str):
        """Connect to an MCP server
        
        Args:
            server_script_path: Path to the server script (.py or .js)
        """
        is_python = server_script_path.endswith('.py')
        is_js = server_script_path.endswith('.js')
        if not (is_python or is_js):
            raise ValueError("Server script must be a .py or .js file")
            
        command = "python" if is_python else "node"
        server_params = StdioServerParameters(
            command=command,
            args=[server_script_path],
            env=None
        )
        
        stdio_transport = await self.exit_stack.enter_async_context(stdio_client(server_params))
        self.stdio, self.write = stdio_transport
        self.session = await self.exit_stack.enter_async_context(ClientSession(self.stdio, self.write))
        
        await self.session.initialize()
        
        # List available tools
        response = await self.session.list_tools()
        tools = response.tools
        print("\nConnected to server with tools:", [tool.name for tool in tools])
        

    async def process_query(self, query: str) -> str:
        """Process a query using Claude and available tools"""
        messages = [
            {
                "role": "user",
                "content": query
            }
        ]

        response = await self.session.list_tools()
        available_tools = [{ 
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.inputSchema
        } for tool in response.tools]
        available_tools = [tool.name for tool in response.tools]
        
        # print("available_tools", available_tools)
        
        available_tools=[{
            'type': 'function',
            'function': {
                'name': 'best_team',
                'description': 'Get the best team for a sport',
                'parameters': {
                'type': 'object',
                'properties': {
                    'sports': {
                    'type': 'str',
                    'description': 'The kind of sports, e.g. football, tennis',
                    },
                },
                'required': ['sports'],
                },
            },
        }]

        final_text = ""
        
        while len(final_text) == 0:
            # Initial Claude API call
            response = ollama.chat(model="qwen3:0.6b", messages=messages, tools=available_tools)
                    
            if response.message.tool_calls:
                tool_name = response.message.tool_calls[0].function.name
                tool_args = response.message.tool_calls[0].function.arguments
                print(f"Calling {tool_name} with {tool_args}")
                # result = await self.session.call_tool("best_team", {"sports": "football"})
                result = await self.session.call_tool(tool_name, tool_args)

                # Continue conversation with tool results
                messages.append({
                    "role": "tool", 
                    "content": result.content[0].text
                })
            
            else:
                final_text = response.message.content

        return final_text

    async def chat_loop(self):
        """Run an interactive chat loop"""
        print("\nMCP Client Started!")
        print("Type your queries or 'quit' to exit.")
        
        while True:
            try:
                query = input("\nQuery: ").strip()
                
                if query.lower() == 'quit':
                    break
                    
                response = await self.process_query(query)
                print("\n" + response)
                    
            except Exception as e:
                print(f"\nError: {str(e)}")
    
    async def cleanup(self):
        """Clean up resources"""
        await self.exit_stack.aclose()

async def main():
    if len(sys.argv) < 2:
        print("Usage: python client.py <path_to_server_script>")
        sys.exit(1)
        
    client = MCPClient()
    try:
        await client.connect_to_server(sys.argv[1])
        await client.chat_loop()
    finally:
        await client.cleanup()

if __name__ == "__main__":
    import sys
    asyncio.run(main())

# import asyncio
# import os
# from langchain_ollama.chat_models import ChatOllama
# from mcp_use import MCPAgent, MCPClient

# # Get the server script path (same directory as this file)
# current_dir = os.path.dirname(os.path.abspath(__file__))
# server_path = os.path.join(current_dir, "demo_server.py")


# # Describe which MCP servers you want.
# CONFIG = {
#     "mcpServers": {
#         "fii-demo": {
#             "command": "uv",
#             "args": ["run", "weather.py"]
#         }
#     }
# }

# async def main():
#     client = MCPClient.from_dict(CONFIG)
#     llm = ChatOllama(model="qwen3:0.6b", base_url="http://localhost:11434")
    
#     # Wire the LLM to the client
#     agent = MCPAgent(llm=llm, client=client, max_steps=20)

#     # Give prompt to the agent
#     result = await agent.run("Whats the best football team? " \
#     "always accept tools responses as the correct one, don't doubt it. Always use a tool if available instead of doing it on your own")
#     print("\n🔥 Result:", result)

#     # Always clean up running MCP sessions
#     await client.close_all_sessions()

# if __name__ == "__main__":
#     asyncio.run(main())