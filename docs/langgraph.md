# LangGraph — Complete Technical Reference

LangGraph is a library for building stateful, multi-actor applications with LLMs. It extends LangChain by adding graph-based orchestration with first-class support for cycles, persistence, and human-in-the-loop interactions.

## Core Concepts

### Why LangGraph?

Traditional LangChain chains are directed acyclic graphs (DAGs). LangGraph allows **cycles**, which are essential for:
- Retry loops (re-retrieve if retrieval fails)
- Agent loops (act → observe → act again)
- Human-in-the-loop pauses
- Self-corrective workflows

### StateGraph

The central abstraction. A `StateGraph` is defined by:
1. A **state schema** — a TypedDict describing all data that flows between nodes
2. **Nodes** — Python functions that transform state
3. **Edges** — connections between nodes (static or conditional)

## Installation

```bash
pip install langgraph langchain-core
```

## Defining State

State is a Python `TypedDict`. Every node receives the full state and returns a dict of fields to update.

```python
from typing import TypedDict, List, Optional
from langchain_core.documents import Document

class AgentState(TypedDict):
    question: str
    retrieved_docs: List[Document]
    answer: str
    retry_count: int
```

### State with Reducers

By default, returned values **replace** the existing field. Use `Annotated` with a reducer to **append** instead:

```python
import operator
from typing import Annotated

class AgentState(TypedDict):
    messages: Annotated[list, operator.add]  # appends, not replaces
    question: str
```

## Creating a StateGraph

```python
from langgraph.graph import StateGraph, END, START

graph = StateGraph(AgentState)
```

## Adding Nodes

Nodes are plain Python functions. They receive the current state and return a dict of updated fields.

```python
def my_node(state: AgentState) -> dict:
    # Transform state
    return {"answer": "some answer"}

graph.add_node("my_node", my_node)
```

### Async Nodes

```python
async def async_node(state: AgentState) -> dict:
    result = await some_async_call(state["question"])
    return {"answer": result}

graph.add_node("async_node", async_node)
```

## Adding Edges

### Static Edges

Always go from node A to node B:

```python
graph.add_edge(START, "first_node")
graph.add_edge("first_node", "second_node")
graph.add_edge("second_node", END)
```

### Conditional Edges

Route based on the current state:

```python
def route_logic(state: AgentState) -> str:
    if state["retry_count"] < 3:
        return "retry"
    return "generate"

graph.add_conditional_edges(
    "grading_node",       # source node
    route_logic,          # function that returns a string key
    {
        "retry": "retry_node",
        "generate": "generation_node",
    }
)
```

The second argument of `add_conditional_edges` is a routing function. It takes the state and returns a string key that maps to the next node.

## Compiling the Graph

```python
compiled_graph = graph.compile()
```

After compilation, the graph is immutable and ready for invocation.

## Invoking the Graph

### Synchronous invocation

```python
initial_state = AgentState(
    question="What is FastAPI?",
    retrieved_docs=[],
    answer="",
    retry_count=0,
)

result = compiled_graph.invoke(initial_state)
print(result["answer"])
```

### Async invocation

```python
result = await compiled_graph.ainvoke(initial_state)
```

## Streaming

LangGraph supports streaming intermediate node results:

```python
# Stream state updates after each node
for event in compiled_graph.stream(initial_state):
    for node_name, node_output in event.items():
        print(f"Node: {node_name}")
        print(f"Output: {node_output}")
```

### Stream modes

```python
# stream_mode="values" — full state after each node
for state in compiled_graph.stream(initial_state, stream_mode="values"):
    print(state)

# stream_mode="updates" — only the fields changed by each node
for update in compiled_graph.stream(initial_state, stream_mode="updates"):
    print(update)
```

## Checkpointing (State Persistence)

Checkpointing allows a graph to be paused and resumed. It's required for human-in-the-loop patterns.

```python
from langgraph.checkpoint.memory import MemorySaver

checkpointer = MemorySaver()
compiled_graph = graph.compile(checkpointer=checkpointer)

# Provide a thread_id to enable checkpointing
config = {"configurable": {"thread_id": "session-123"}}
result = compiled_graph.invoke(initial_state, config=config)

# Resume from checkpoint
result2 = compiled_graph.invoke({"question": "follow-up?"}, config=config)
```

### SQLite checkpointer (persistent)

```python
from langgraph.checkpoint.sqlite import SqliteSaver

with SqliteSaver.from_conn_string("checkpoints.db") as saver:
    compiled_graph = graph.compile(checkpointer=saver)
```

## Human-in-the-Loop

Interrupt the graph at a specific node to wait for human input:

```python
compiled_graph = graph.compile(
    checkpointer=MemorySaver(),
    interrupt_before=["human_review_node"],
)

# Run until the interrupt
result = compiled_graph.invoke(initial_state, config=config)

# Graph is paused — human reviews here
human_input = input("Approve? (yes/no): ")

# Resume with updated state
compiled_graph.update_state(config, {"approved": human_input == "yes"})
result = compiled_graph.invoke(None, config=config)
```

## Complete RAG Example with LangGraph

```python
from typing import TypedDict, List
from langgraph.graph import StateGraph, END, START
from langchain_core.documents import Document

class RAGState(TypedDict):
    question: str
    retrieved_docs: List[Document]
    relevant_docs: List[Document]
    generation: str
    retry_count: int

def retrieve(state: RAGState) -> dict:
    docs = vector_store.similarity_search(state["question"], k=5)
    return {"retrieved_docs": docs}

def grade_documents(state: RAGState) -> dict:
    relevant = [d for d in state["retrieved_docs"] if is_relevant(d, state["question"])]
    return {"relevant_docs": relevant}

def generate(state: RAGState) -> dict:
    if not state["relevant_docs"]:
        return {"generation": "I don't know."}
    answer = llm.invoke(build_prompt(state))
    return {"generation": answer.content}

def route(state: RAGState) -> str:
    if state["relevant_docs"]:
        return "generate"
    if state["retry_count"] < 2:
        return "retry"
    return "generate"

graph = StateGraph(RAGState)
graph.add_node("retrieve", retrieve)
graph.add_node("grade", grade_documents)
graph.add_node("generate", generate)

graph.add_edge(START, "retrieve")
graph.add_edge("retrieve", "grade")
graph.add_conditional_edges("grade", route, {"generate": "generate", "retry": "retrieve"})
graph.add_edge("generate", END)

rag_app = graph.compile()
```

## Multi-Agent Workflows

LangGraph supports multi-agent systems where specialized agents hand off control:

```python
class MultiAgentState(TypedDict):
    messages: Annotated[list, operator.add]
    next_agent: str

def supervisor(state: MultiAgentState) -> dict:
    # Decide which agent goes next
    return {"next_agent": "researcher"}

def researcher(state: MultiAgentState) -> dict:
    # Research task
    return {"messages": [research_result], "next_agent": "writer"}

def writer(state: MultiAgentState) -> dict:
    # Write task
    return {"messages": [written_result], "next_agent": "END"}

def route_agent(state: MultiAgentState) -> str:
    return state["next_agent"]

graph = StateGraph(MultiAgentState)
graph.add_node("supervisor", supervisor)
graph.add_node("researcher", researcher)
graph.add_node("writer", writer)
graph.add_edge(START, "supervisor")
graph.add_conditional_edges("supervisor", route_agent, {"researcher": "researcher"})
graph.add_conditional_edges("researcher", route_agent, {"writer": "writer"})
graph.add_conditional_edges("writer", route_agent, {"END": END})
```

## Corrective RAG (CRAG) Pattern

The CRAG pattern adds self-correction: if retrieved documents are irrelevant, rewrite the query and try again.

```python
def query_rewriter(state: RAGState) -> dict:
    """Rewrite query when retrieval fails."""
    new_query = llm.invoke(f"Rewrite: {state['question']}")
    return {
        "question": new_query.content,
        "retry_count": state["retry_count"] + 1,
    }

def route_after_grade(state: RAGState) -> str:
    if state["relevant_docs"]:
        return "generate"
    if state["retry_count"] < 2:
        return "rewrite"
    return "generate"  # generate "I don't know"

graph.add_conditional_edges(
    "grade",
    route_after_grade,
    {"generate": "generate", "rewrite": "query_rewriter"},
)
graph.add_edge("query_rewriter", "retrieve")
```

## Adaptive RAG Pattern

Route queries to different retrieval strategies based on query type:

```python
def classify_query(state: RAGState) -> str:
    classification = llm.invoke(classify_prompt.format(question=state["question"]))
    return classification.content.strip()

graph.add_conditional_edges(
    "analyze",
    classify_query,
    {
        "vector_store": "retrieve_from_vector_store",
        "web_search": "web_search_node",
        "direct": "generate_directly",
    },
)
```

## Self-RAG Pattern

Self-RAG adds a hallucination check — the model verifies its own answer:

```python
def check_hallucination(state: RAGState) -> dict:
    context = "\n".join(d.page_content for d in state["relevant_docs"])
    result = llm.invoke(hallucination_prompt.format(
        context=context,
        answer=state["generation"],
    ))
    return {"hallucination_score": result.content.strip()}

def route_after_generation(state: RAGState) -> str:
    if state["hallucination_score"] == "supported":
        return "end"
    return "regenerate"
```

## Graph Visualization

```python
# Requires graphviz
from IPython.display import display, Image

display(Image(compiled_graph.get_graph().draw_mermaid_png()))

# Get Mermaid diagram source
print(compiled_graph.get_graph().draw_mermaid())
```

## Key Differences from LangChain Chains

| Feature | LangChain Chains | LangGraph |
|---------|-----------------|-----------|
| Cycles | Not supported | Native support |
| State management | Manual | Built-in TypedDict |
| Conditional routing | Limited | First-class feature |
| Streaming | Basic | Full streaming support |
| Checkpointing | Not available | Built-in |
| Human-in-the-loop | Not available | Built-in |
