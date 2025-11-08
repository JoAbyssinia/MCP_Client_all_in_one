import asyncio
import os
import sys
import logging
from typing import Optional

logging.basicConfig(level=logging.INFO)
from contextlib import AsyncExitStack

"""
MCP Client for interacting with MCP servers and Google Gemini GenAI.

Author: Yohannes Yimam
Date: November 8, 2025

This client connects to MCP servers, processes queries using Google Gemini GenAI, and provides an interactive chat loop for user interaction.
"""
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

model="gemini-2.5-flash"

class MCPClient:
   """
   MCPClient handles connection to MCP servers, processes queries using Google Gemini GenAI,
   and manages an interactive chat loop for user interaction.

   Author: Yohannes Yimam
   """

   def __init__(self):
      self.session: Optional[ClientSession] = None
      self.exit_stack = AsyncExitStack()
      self.client = genai.Client()

   
   async def connect_to_server(self, server_script_path: str):
      """
      Connect to an MCP server.

      Args:
         server_script_path: Path to the server script (.py, .js, .jar, or docker image)

      Author: Yohannes Yimam
      """
      is_python = server_script_path.endswith('.py')
      is_js = server_script_path.endswith('.js')
      is_java = server_script_path.endswith('.jar')
      is_docker = server_script_path.startswith("mcp") 
      if not (is_python or is_js or is_java or is_docker):
         raise ValueError("Server script must be a .py, .js or .jar or docker file")
      
      if is_java:
         command = "java"
         args = [
               "-Dspring.ai.mcp.server.stdio=true",
               "-Dspring.main.web-application-type=none",
               "-Dlogging.pattern.console=",
               "-jar",
               server_script_path
               ]
      elif is_docker:
         command = "docker"
         args = [
               "run",
               "-i",
               "--rm",
               "-p",
               "8080:8080",
               server_script_path
               ]
      else:
         command = "python" if is_python else "node"
         args = [server_script_path]

      server_params = StdioServerParameters(
         command=command,
         args=args,
         env=None
      )

      stdio_transport = await self.exit_stack.enter_async_context(stdio_client(server_params))
      self.stdio, self.write = stdio_transport
      self.session = await self.exit_stack.enter_async_context(ClientSession(self.stdio, self.write))

      await self.session.initialize()

      # List available tools
      response = await self.session.list_tools()
      tools = response.tools
      logging.info("Connected to server with tools: %s", [tool.name for tool in tools])
      
   async def process_query(self, query: str) -> str:
      """Process a query using Google gemini genai and available tools"""

      message = [
         {
            "role": "user",
            "content": query
         }
      ]

      # List available tools
      response = await self.session.list_tools()
      tools = [
                types.Tool(
                    function_declarations=[
                        {
                            "name": tool.name,
                            "description": tool.description,
                            "parameters": {
                                k: v
                                for k, v in tool.inputSchema.items()
                                if k not in ["additionalProperties", "$schema"]
                            },
                        }
                    ]
                )
                for tool in response.tools
            ]


      # Initial Gemini genai API call
      response = self.client.models.generate_content(
         model=model,
         contents=query,
         config = types.GenerateContentConfig(
            system_instruction = "Your name is John, you are a helpful assistant that can call tools to answer user queries." \
            "always before calling a tool make sure you have the right parameters. " \
            "like if you asked to get current weather in a city, make sure you have the city lattitude and longitude. " \
            "if you don't have the right parameters, ask the user for more information. ",
            temperature=0,
            tools= tools
         )
      )

      # Process Gemini response and handle tool-use requests
      final_text = []
      tool_results = []

      if hasattr(response, "candidates"):
         for candidate in response.candidates:
            if hasattr(candidate, "content"):
               for part in candidate.content.parts:
                  # Handle function_call objects
                  if hasattr(part, "function_call") and part.function_call:
                     function_call = part.function_call
                     tool_name = function_call.name
                     tool_args = function_call.args

                     # Execute tool call
                     result = await self.session.call_tool(tool_name, tool_args)
                     tool_results.append(
                        f"Tool `{tool_name}` called with args {tool_args}. Result: {result.content[0].text}"
                     )
                  # Handle regular text parts
                  elif hasattr(part, "text"):
                     final_text.append(part.text)
                  elif isinstance(part, str):
                     final_text.append(part)

      # If there are tool results, ask Gemini to summarize and respond
      if tool_results:
         summary_prompt = (
            f"User asked: {query}\n"
            "Here are the results from the tools you called:\n"
            + "\n".join(tool_results)
            + "\nPlease use these results to answer the user's question in a helpful way."
         )
         response2 = self.client.models.generate_content(
            model=model,
            contents=summary_prompt,
            config=types.GenerateContentConfig(
               system_instruction="You are a helpful assistant that summarizes tool results for the user.",
               temperature=0.5,
               tools=tools
            )
         )                   

      # Get the model's summary response
         if hasattr(response2, "candidates"):
            for candidate in response2.candidates:
               if hasattr(candidate, "content"):
                  for part in candidate.content.parts:
                     if hasattr(part, "text"):
                        final_text.append(part.text)
                     elif isinstance(part, str):
                        final_text.append(part)

      if not final_text:
         final_text.append("No response from Gemini model.")
      return "\n".join(final_text)



   async def chat_loop(self):
      """Run an interactive chat loop"""
      logging.info("MCP Client Started!")
      logging.info("Type your queries or 'quit' to exit.")

      memory = []

      while True:
         try:
               query = input("\nQuery: ").strip()

               if query.lower() == 'quit':
                  break
               
               response = await self.process_query(';'.join(memory) +" " + query)
               logging.info("%s", response)
               memory.append(f"user: {query}, assistant: {response}")


         except Exception as e:
               logging.error("Error: %s", str(e))

   async def cleanup(self):
      """Clean up resources"""
      await self.exit_stack.aclose()


async def main():
   if not os.getenv("WEATHER_JAVA_SERVER") or not os.getenv("WEATHER_SERVER") or not os.getenv("WIKIPEDIA_SERVER"):
      print("Please set WEATHER_JAVA_SERVER, WEATHER_SERVER and WIKIPEDIA_SERVER environment variables in .env file.")
      sys.exit(1)
   mcp_servers = [os.getenv("WEATHER_SERVER"),
                  os.getenv("WEATHER_JAVA_SERVER"),
                  os.getenv("WIKIPEDIA_SERVER")]
   client = MCPClient()
   try:
      for server in mcp_servers:
         await client.connect_to_server(server_script_path=server)
      await client.chat_loop()
   finally:
      await client.cleanup()

if __name__ == "__main__":
   import sys
   asyncio.run(main())