# EquityAI — Complete Interview Preparation Guide

> Based on branch: `feature/enhanceETLAndAI` — the current state of the codebase
> 7 sub-agents, pure LangGraph (no deepagents dependency), causal intelligence fully implemented

---

## MASTER ARCHITECTURE DIAGRAM

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                              USER / FRONTEND                                          │
│              React 19 + TypeScript + Vite + Tailwind CSS v4 (Port 5173)              │
│          ChatView | PortfolioView | ComparisonWorkspaceView | DiscoveryView          │
└──────────────────────────────────┬──────────────────────────────────────────────────┘
                                   │ HTTP POST /chat/query
                                   ▼
┌──────────────────────────────────────────────────────────────────────────────────────┐
│                          FastAPI Backend (Port 8001)                                   │
│                                                                                      │
│  ChatService.process_query()                                                          │
│  ├── Enriches message (user_id, upload_id, expertise_level)                          │
│  ├── Creates/retrieves ChatSession                                                    │
│  └── Calls build_research_agent() → singleton LangGraph graph                         │
│                                                                                      │
│  ┌────────────────────────────────────────────────────────────────────────────────┐  │
│  │                    LangGraph Orchestrator (3-node graph)                        │  │
│  │                                                                                │  │
│  │   MessagesState (flat list of LangChain messages, keyed by thread_id)           │  │
│  │                                                                                │  │
│  │      ┌──────────┐      _route_after_agent()   ┌──────────────────┐            │  │
│  │      │          │  ┌─────────────────────────▶│   tools node     │            │  │
│  │      │  AGENT   │──┤  (resolve_company,       │   (ToolNode)     │            │  │
│  │      │  (Iris)  │  │   internet_search,       └────────┬─────────┘            │  │
│  │      │          │  │   memory_read/write,               │                      │  │
│  │      └────┬─────┘  │   read_skill)               ┌──────▼──────────┐           │  │
│  │           │        │                             │   TOOL OUTPUT   │           │  │
│  │           │        │                             │   (ToolMessage) │           │  │
│  │           │        │                             └──────┬──────────┘           │  │
│  │           │        │                                    │                      │  │
│  │           │        │  ┌─────────────────────────────────┘                      │  │
│  │           │        │  │  (both loop back to agent)                             │  │
│  │           │        │  │                                                        │  │
│  │           │        └──┤─────────────────────────┐                              │  │
│  │           │           │                         ▼                              │  │
│  │           │           │           ┌──────────────────────────┐                 │  │
│  │           │           │           │  sub_agent node          │                 │  │
│  │           │           │           │  Executes task_subagent  │                 │  │
│  │           │           │           │  → 7 specialist graphs   │                 │  │
│  │           │           │           └────────────┬─────────────┘                 │  │
│  │           │           │                        │                                │  │
│  │           │           │           ┌────────────▼─────────────────────────────┐  │  │
│  │           │           │           │  sub_agent node runs sub-agent's own     │  │  │
│  │           │           │           │  2-node ReAct graph (agent ⇄ tools)      │  │  │
│  │           │           │           │  → returns final output as ToolMessage   │  │  │
│  │           │           │           └──────────────────────────────────────────┘  │  │
│  │           │           │                                                         │  │
│  │           │           │  if no tool calls in response → END                     │  │
│  │           ▼           │                                                         │  │
│  │      ┌────────┐       │                                                         │  │
│  │      │  END   │◄──────┘                                                         │  │
│  │      └────────┘                                                                 │  │
│  └────────────────────────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────────────────────────┘
         │                        │                          │
         ▼                        ▼                          ▼
┌────────────────┐    ┌────────────────────┐    ┌──────────────────────────┐
│  PostgreSQL 15 │    │  Qdrant (Port 6333)│    │  Celery Workers (Redis)  │
│  (Port 5432)   │    │                    │    │                          │
│                │    │  Collections:      │    │  sync_commodity_prices   │
│  • companies   │    │  company_filings   │    │  (every 15 min)          │
│  • securities  │    │  user_uploads      │    │                          │
│  • filings     │    │                    │    │  monitor_geopolitical    │
│  • commodity   │    │  Each chunk:       │    │  _events (every hour)    │
│    _prices     │    │  • 768d embedding  │    │                          │
│  • geopolitical│    │  • text + metadata │    │  process_filing          │
│    _events     │    │  • page_number     │    │  (on-demand per filing)  │
│  • causal_     │    │    (user uploads)  │    │                          │
│    chains      │    │  • company_id      │    │  News fetch + classify   │
│  • sector_     │    │    (filings)       │    │  (RSS → FinBERT +        │
│    exposures   │    │                    │    │   NewsClassifier)        │
│  • causal_     │    │                    │    │                          │
│    insights    │    │                    │    │                          │
│  • classified  │    │                    │    │                          │
│    _news       │    │                    │    │                          │
│  • portfolios  │    │                    │    │                          │
│  • users       │    │                    │    │                          │
│  • chat_*      │    │                    │    │                          │
└────────────────┘    └────────────────────┘    └──────────────────────────┘
```

**Key**: Three Docker services (PostgreSQL 15, Qdrant, Redis 7). Backend is FastAPI. The orchestrator is a pure LangGraph `StateGraph` — **no deepagents dependency**. Sub-agents are compiled as independent 2-node mini-graphs dispatched via `task_subagent` tool.

---

## AREA 0 — DEEPAGENTS WAS REMOVED: WHY PURE LANGGRAPH

### 0.1 What Happened

The `feature/enhanceETLAndAI` branch **removed the `deepagents` dependency entirely**. Every file header now reads: `"""No deepagents dependency — all LangGraph-native."""`. The orchestrator, sub-agent dispatch, memory system, and skill loading are all rebuilt manually using raw LangGraph primitives.

### 0.2 What `create_deep_agent()` Used to Give Us (Now Built Manually)

| Capability | What deepagents Gave | What We Now Build Manually |
|---|---|---|
| Graph compilation | Single `create_deep_agent()` call | `StateGraph(MessagesState)` + `add_node` × 3 + `add_edge` + `add_conditional_edges` |
| Sub-agent dispatch | Built-in `task` tool with auto-compilation | `task_subagent()` tool function + `_build_subagent_graph()` factory (60 lines) |
| Conditional routing | Framework-managed | `_route_after_agent()` — explicit check: did LLM call `task_subagent`? → sub_agent node; other tools? → tools node; else → END |
| CompositeBackend | `/memories/*` → StoreBackend, else → StateBackend | Flat-file `memory_read`/`memory_write`/`read_skill` tools (77 lines) |
| Skill seeding | Auto-discovery + injection | `_seed_skills()` copies SKILL.md files to runtime dir at startup |
| Checkpointer | Auto-wired | `MemorySaver` singleton, passed to `graph.compile(checkpointer=...)` |
| State model | MessagesState | MessagesState (same) |

### 0.3 Why Remove deepagents — 5 Concrete Reasons

**1. Control over graph structure**: The orchestrator needs a specific 3-node layout — `agent` routes conditionally to either `tools` (regular tools) or `sub_agent` (specialist dispatch), both loop back to `agent`. deepagents abstracts this, making it hard to customize the routing logic when model-specific workarounds are needed.

**2. ToolMessage sanitization for Groq**: Groq's `gpt-oss` models **reject** `null`, empty string, or list-type content in `ToolMessage`. We wrote `_tools_node` and `safe_tools_node` wrapper functions (~20 lines each) that defensively pad every ToolMessage content:
```python
if content is None:       content = "[no data]"
elif isinstance(content, list): content = str(content) if content else "[no data]"
elif content == "":       content = "[no data]"
```
This sanitization would have been impossible to inject into deepagents' internal tool node without forking the library.

**3. Flat-file memory is simpler than CompositeBackend**: The actual memory needs are: read a text file, write a text file, read a skill markdown file. A `CompositeBackend` with `StoreBackend`, `StateBackend`, routing rules, and LangGraph Store dependencies is overkill. Three 15-line tool functions do the job.

**4. Deterministic, transparent conditional routing**: `_route_after_agent()` is a 12-line function that explicitly checks: "did the LLM ask for `task_subagent`? If yes → sub_agent node. Otherwise if any tool → tools node. Otherwise → END." This is trivially debuggable. deepagents' internal routing was opaque.

**5. Zero external dependency**: Removing `deepagents` eliminates a transitive dependency chain and version-lock risk. The project now depends only on `langgraph`, `langchain-core`, and `langchain-openai` — all first-party LangChain ecosystem packages.

### 0.4 Why Not a Typed ResearchState? (MessagesState vs TypedDict)

The design plan (`plans/04_langgraph_agent_design.md`) describes a typed state:
```python
class ResearchState(TypedDict):
    company_ids: Optional[List[UUID]]
    query_mode: QueryMode
    financial_data: Optional[Dict[str, Any]]
    ratio_data: Optional[Dict[str, Any]]
    # ... 15 more typed fields
```

This was **not implemented**. The actual system uses `MessagesState` — a flat list of LangChain messages. All context flows through message content.

**Why MessagesState was chosen**:
- LangGraph's `ToolNode`, `tools_condition`, and `MessagesState` work together seamlessly out of the box
- Sub-agents receive context as natural language task descriptions: `task_subagent(name="causal", task="Analyze hidden patterns in this portfolio...")`
- No schema to maintain — add a new sub-agent, just write its prompt and tools
- The orchestrator's system prompt, tool outputs, and sub-agent results all flow through the same message pipe

**The tradeoff**: Sub-agents parse company IDs, focus areas, and context from natural language text. When the orchestrator writes `"Analyze company uuid-tcs-123 focusing on revenue trends"`, the sub-agent must extract `"uuid-tcs-123"` from text. This is fragile — a typed state with `company_ids: List[UUID]` would be unambiguous. But it works, and it was dramatically faster to implement than defining, reducing, and wiring a 20-field TypedDict.

**When would a typed state be worth it?** If the system needed programmatic state inspection (e.g., "show me all companies mentioned in this conversation"), if sub-agents needed to read structured data from each other's outputs, or if the routing logic needed to branch based on state fields. For the current hub-and-spoke architecture where the orchestrator is the sole conductor, MessagesState is sufficient.

### 0.5 Interview Q&A — Architecture Decisions

**Q: "Why did you remove deepagents and build with raw LangGraph?"**

We started with `create_deep_agent()` because it gave us sub-agent delegation, CompositeBackend memory, and skill seeding without writing graph plumbing. But as we added features, we hit three concrete constraints. First, Groq's `gpt-oss` models reject null or empty ToolMessage content — we needed custom tool node wrappers that sanitize every message, and deepagents' internal tool node was opaque to us. Second, we wanted explicit control over conditional routing — our `_route_after_agent()` function checks whether the LLM called `task_subagent` vs regular tools vs direct response, giving us deterministic, debuggable routing in 12 lines. Third, our memory needs turned out to be simple — read/write text files — and a CompositeBackend with StoreBackend routing rules was overkill. We rebuilt everything in ~400 lines of LangGraph code that's fully transparent. The tradeoff was writing graph boilerplate manually vs. having an opaque framework layer. For a production financial system where debugging agent behavior is critical, transparency won.

**Q: "Why MessagesState instead of a typed ResearchState?"**

Speed of implementation and ecosystem compatibility. LangGraph's `ToolNode`, `tools_condition`, and `MessagesState` work together without any schema wiring. A typed ResearchState with 15+ fields would require defining the TypedDict, writing reducer functions for each field, and modifying every node to read/write specific state keys instead of appending messages. MessagesState let us go from zero to working multi-agent system in days instead of weeks. The cost is that sub-agents parse context from natural language task descriptions — when the orchestrator writes `"Analyze company uuid-tcs-123"`, the sub-agent must extract that UUID from text. If I were rebuilding specifically for production determinism, I'd use a typed state. For the current hub-and-spoke architecture where the orchestrator is the sole conductor and sub-agents are fire-and-forget, MessagesState is the right tradeoff.

---

## AREA 1 — LANGGRAPH ORCHESTRATION (PURE, NO DEEPAGENTS)

### 1.1 The 3-Node Graph Structure

```
                      ┌──────────┐
                      │  START   │
                      └────┬─────┘
                           │
                           ▼
                 ┌──────────────────┐
                 │   agent node     │
                 │  (LLM + tools)   │
                 │  Iris the        │
                 │  orchestrator    │
                 └────────┬─────────┘
                          │
              ┌───────────┼───────────┐
              │           │           │
    LLM called │   LLM called  │  LLM produced
    task_       │   regular     │  final answer
    subagent    │   tool        │  (no tool calls)
              │           │           │
              ▼           ▼           ▼
    ┌─────────────┐ ┌──────────┐  ┌──────┐
    │ sub_agent   │ │  tools   │  │ END  │
    │ node        │ │  node    │  └──────┘
    └──────┬──────┘ └────┬─────┘
           │             │
           │  (both loop back)
           └──────┬──────┘
                  ▼
          ┌──────────────┐
          │ agent node   │  ← Think again with new information
          └──────────────┘
```

**Code** (from `src/agents/orchestrator.py`):
```python
graph = StateGraph(MessagesState)
graph.add_node("agent", _agent_node_factory(llm, all_tools, system_msg))
graph.add_node("tools", _tools_node)
graph.add_node("sub_agent", _sub_agent_node)

graph.add_edge(START, "agent")
graph.add_conditional_edges(
    "agent",
    _route_after_agent,
    {"tools": "tools", "sub_agent": "sub_agent", "end": END},
)
graph.add_edge("tools", "agent")
graph.add_edge("sub_agent", "agent")
```

### 1.2 The Conditional Router — `_route_after_agent()`

```python
def _route_after_agent(state: MessagesState) -> str:
    messages = state["messages"]
    last_msg = messages[-1]

    if hasattr(last_msg, "tool_calls") and last_msg.tool_calls:
        tool_names = [tc.get("name", "") for tc in last_msg.tool_calls]
        if "task_subagent" in tool_names:
            return "sub_agent"        # delegate to specialist
        return "tools"                # execute regular tools
    return "end"                      # final answer
```

This is the **LLM-as-router** pattern: the orchestrator's system prompt contains a routing table mapping user intents to sub-agent names. The LLM interprets the query, decides which sub-agent (if any) to call, and emits a `task_subagent(name="causal", task="...")` tool call. `_route_after_agent` simply detects this and routes to the `sub_agent` node.

**Why conditional edges over LLM-only routing?** The edge gives us two things: (1) the `sub_agent` node provides a clean boundary where sub-agent execution is isolated from the main agent loop, and (2) `_route_after_agent` is a pure Python function — deterministic, testable, debuggable. The non-deterministic part (which sub-agent to call) is handled by the LLM interpreting the prompt. The deterministic part (where to route based on the LLM's decision) is handled by code.

### 1.3 Sub-Agent Dispatch — `task_subagent()`

```python
def task_subagent(name: str, task: str) -> str:
    graphs = _get_subagent_graphs()    # lazy-load compiled mini-graphs
    if name not in graphs:
        return f"Unknown sub-agent '{name}'. Available: {', '.join(graphs.keys())}"
    result = graphs[name].invoke(
        {"messages": [HumanMessage(content=task)]},
        config={"recursion_limit": 50},
    )
    return result["messages"][-1].content
```

Each sub-agent is a **compiled LangGraph graph** built by `_build_subagent_graph(spec)`, cached in a registry dict. When the orchestrator calls `task_subagent(name="causal", task="...")`, it looks up the compiled graph, invokes it with the task as input, and returns the final message content. The sub-agent runs its own tool-calling loop internally.

### 1.4 Sub-Agent Graph Factory — `_build_subagent_graph(spec)`

```python
def _build_subagent_graph(spec: dict) -> Any:
    llm = get_llm()
    tools = spec["tools"]

    graph = StateGraph(MessagesState)
    graph.add_node("agent", sub_agent_node)      # LLM bound to spec's tools
    graph.add_node("tools", safe_tools_node)      # sanitized ToolNode
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", tools_condition)
    graph.add_edge("tools", "agent")
    return graph.compile()
```

Each of the 7 sub-agents gets its own **2-node ReAct graph**: `agent` (LLM thinks + calls tools) ⇄ `tools` (executes). The `tools_condition` from LangGraph prebuilt handles the standard "if tool call → tools node, else → END" pattern. The `safe_tools_node` sanitizes ToolMessage content for Groq compatibility.

### 1.5 The Orchestrator's Routing Table (LLM Prompt)

From `ORCHESTRATOR_PROMPT`:

```
| Sub-agent          | When to use                                              |
|--------------------|----------------------------------------------------------|
| company-analysis   | Single company or ticker                                 |
| comparison         | Compare 2-5 companies                                    |
| portfolio          | Portfolio, holdings, allocation                          |
| news-sentiment     | News, sentiment, headlines                               |
| doc-insight        | Uploaded document or upload_id                           |
| thematic-discovery | "Where to invest", new opportunities, stock picks        |
| causal             | "Hidden patterns", "what's not obvious", "causal chains" |
```

The LLM reads the query, matches to this table, and emits `task_subagent(name="...", task="...")`. This is the only routing mechanism — there's no hardcoded intent classifier. The tradeoff is flexibility (add a sub-agent by updating the prompt table) vs determinism (LLM might misroute).

### 1.6 The ReAct Loop — A Full Trace

User asks: _"What hidden risks should I know about in my portfolio?"_

```
CYCLE 1 — agent node
  Iris: "This is a causal pattern detection query. Let me first check memory."
  → tool_call: memory_read("user_preferences.txt")
  → tool_call: memory_read("research_notes/portfolio_analysis.txt")

CYCLE 1 — tools node
  memory_read executes → returns user preferences and past research notes

CYCLE 2 — agent node
  Iris: "User wants hidden pattern analysis of their portfolio. Need portfolio ID first.
         Then delegate to causal sub-agent."
  → tool_call: task_subagent(name="causal", task="Analyze hidden patterns...")

CYCLE 2 — sub_agent node
  Causal sub-agent's OWN ReAct loop:
    Sub-Agent THINK → "Need commodity data + geopolitical events + portfolio analysis"
    Sub-Agent ACT   → get_commodity_price_summary(days=7)
    Sub-Agent OBSERVE → WTI: +4.2%, Natural Gas: +3.8%, Gold: -1.2%
    Sub-Agent ACT   → get_recent_geopolitical_events(hours=48)
    Sub-Agent OBSERVE → 3 events: Middle East tension, Russia pipeline issue
    Sub-Agent ACT   → get_portfolio_causal_analysis(portfolio_id)
    Sub-Agent OBSERVE → 5 insights: Oil exposure in Aviation, Gas → Fertilizer chain
    Sub-Agent ACT   → get_market_hidden_patterns()
    Sub-Agent OBSERVE → commodity_volatility pattern + sector_bullish_news pattern
    Sub-Agent THINK → Synthesize: "Hidden Pattern Detected: Natural Gas +4.2%..."
  → Returns final output

CYCLE 2 — agent node (after sub_agent returns)
  Iris: "Causal analysis complete. Synthesizing final answer..."
  → No tool calls → final response
```

### 1.7 Memory System — Flat Files, Not CompositeBackend

```
workflow_runs/
├── memories/
│   ├── user_preferences.txt       ← "expertise_level=advanced, sectors=IT,Pharma"
│   ├── watchlist.txt              ← "TCS\nInfosys\nHDFC Bank\n"
│   └── research_notes/
│       ├── TCS.txt                ← "Q4FY25: Revenue ₹62,500 Cr, margin 24.5%..."
│       └── HDFC_Bank.txt
└── skills/                        ← seeded at startup from src/agents/skills/
    ├── indian-equity-analysis/SKILL.md
    ├── annual-report-analysis/SKILL.md
    └── portfolio-strategy/SKILL.md
```

Three tool functions expose this to the orchestrator:
- `memory_read(path)` → reads file, returns content or "File not found"
- `memory_write(path, content)` → writes file, auto-creates directories
- `read_skill(skill_name)` → reads `SKILL.md` from the skills directory

At startup, `_ensure_directories()` creates the directory structure and `_seed_skills()` copies skill files from `src/agents/skills/` to `workflow_runs/skills/`.

The checkpointer is `MemorySaver` — persists conversation state within a session (keyed by `thread_id`), but lost on server restart. Production would use `PostgresSaver`.

### 1.8 ToolMessage Sanitization — Why It Matters

This is a **critical production detail**. Both `_tools_node` (orchestrator) and `safe_tools_node` (sub-agents) wrap LangGraph's `ToolNode` with defensive content sanitization:

```python
for msg in msgs:
    if isinstance(msg, ToolMessage):
        content = msg.content
        if content is None:       content = "[no data]"
        elif isinstance(content, list): content = str(content) if content else "[no data]"
        elif content == "":       content = "[no data]"
```

Groq's `gpt-oss` models (like `moonshotai/kimi-k2-instruct`) return HTTP 400 if any `ToolMessage` has `null`, empty string, or list-type content. Without this wrapper, certain tool outputs (e.g., a vector search returning empty results with `content=[]`) would crash the entire agent run. The wrapper catches all three edge cases and substitutes a safe string. This is the kind of detail that separates a prototype from production code.

### 1.9 Interview Q&A — Orchestration

**Q: "Walk me through from 'Analyze TCS' to the response appearing."**

`POST /chat/query` hits `ChatService.process_query()`. The service enriches the message with `user_id`, `expertise_level`, and any `upload_id`, then resolves or creates a `ChatSession` in PostgreSQL. It calls `build_research_agent()` which returns the singleton compiled LangGraph graph. The graph is invoked with `agent.invoke({"messages": [enriched_msg]}, config={"configurable": {"thread_id": session_id}})`. Inside the graph, the `agent` node runs — Iris reads `user_preferences.txt` for context, sees "TCS" is a single-company query per the routing table, calls `resolve_company("TCS")` to get the UUID, then emits `task_subagent(name="company-analysis", task="Analyze company uuid-tcs-123...")`. The `_route_after_agent` function directs to the `sub_agent` node. The company-analysis sub-agent runs its own 2-node ReAct loop: calls `get_latest_financials`, `calculate_ratios`, `detect_risk_flags`, `search_filings`, `get_recent_news` — each cycle is think → tool call → observe. The sub-agent returns a structured report. Back in the orchestrator's agent node, Iris synthesizes the sub-agent output into the final response. The `ChatMessage` pair is persisted, and the response is returned.

**Q: "Why did you remove deepagents and build your own graph?"**

Three concrete reasons. First, Groq model compatibility — Groq's `gpt-oss` models reject null/empty/list ToolMessage content, and we needed custom tool node wrappers to sanitize every message. deepagents' internal tool node was opaque — we couldn't inject this sanitization without forking the library. Second, routing transparency — `_route_after_agent()` is 12 lines of Python that explicitly checks "did the LLM call task_subagent?" vs "did it call a regular tool?" vs "is this a final answer?" This is trivially debuggable. Third, our memory needs turned out to be file read/write — three 15-line tool functions, not a CompositeBackend with StoreBackend routing. The tradeoff: we wrote ~400 lines of graph plumbing, but every line is transparent and debuggable.

**Q: "How does the orchestrator decide which sub-agent to call?"**

The orchestrator's system prompt contains a routing table mapping user intents to sub-agent names — "single company → company-analysis", "compare → comparison", "hidden patterns → causal", and so on. The LLM reads the user's query, interprets the intent, and emits a `task_subagent(name="causal", task="Describe what to analyze")` tool call. `_route_after_agent` detects the `task_subagent` tool name and routes to the `sub_agent` node. There's no hardcoded intent classifier — the LLM IS the router. This gives us flexibility (add a sub-agent by updating the prompt table, no code changes) at the cost of non-determinism (LLM might misroute). For production, I'd add a lightweight classifier pre-step for known intents, falling back to LLM routing for ambiguous queries.

---

## AREA 2 — THE 7 SUB-AGENTS IN DEPTH

### 2.1 Tool-to-Sub-Agent Matrix

```
TOOL                                │ co │ cmp │ por │ new │ doc │ them│ cau │
────────────────────────────────────┼────┼─────┼─────┼─────┼─────┼─────┼─────┤
get_latest_financials               │ ✓  │  ✓  │     │     │     │     │     │
calculate_ratios                    │ ✓  │  ✓  │     │     │     │     │     │
detect_risk_flags                   │ ✓  │     │     │     │     │     │     │
search_filings                      │ ✓  │  ✓  │     │     │     │     │     │
get_recent_news                     │ ✓  │     │  ✓  │  ✓  │     │     │     │
get_portfolio_holdings              │    │     │  ✓  │     │     │     │     │
calculate_portfolio_metrics         │    │     │  ✓  │     │     │     │     │
get_user_primary_portfolio          │    │     │  ✓  │     │     │     │     │
search_user_upload                  │    │     │     │     │  ✓  │     │     │
parse_pdf / parse_ppt / fetch_url   │    │     │     │     │  ✓  │     │     │
thematic_discovery_search           │    │     │     │     │     │  ✓  │     │
internet_search                     │    │     │     │  ✓  │     │     │     │
resolve_company                     │ ORCHESTRATOR ONLY (not a sub-agent tool)   │
get_commodity_price_summary         │    │     │     │     │     │     │  ✓  │
get_recent_geopolitical_events      │    │     │     │     │     │     │  ✓  │
get_classified_news_impact          │    │     │     │     │     │     │  ✓  │
get_portfolio_causal_analysis       │    │     │     │     │     │     │  ✓  │
get_market_hidden_patterns          │    │     │     │     │     │     │  ✓  │
memory_read / memory_write          │ ORCHESTRATOR ONLY                         │
read_skill                          │ ORCHESTRATOR ONLY                         │
```

### 2.2 Company Deep-Dive (`company-analysis`)

```
┌──────────────────────────────────────────────────────────────────────┐
│  INPUT: company_id (UUID), optional focus area                       │
│                                                                      │
│  TOOLS (5): get_latest_financials, calculate_ratios,                 │
│             detect_risk_flags, search_filings, get_recent_news       │
│                                                                      │
│  WORKFLOW (prompt-prescribed sequence):                              │
│                                                                      │
│  Step 1 → get_latest_financials(company_id, periods=4)               │
│           FMP API: quarterly revenue, PAT, EBITDA, balance sheet     │
│  Step 2 → calculate_ratios(company_id)                               │
│           PE, PB, ROE, D/E, interest coverage, current ratio,        │
│           net margin, revenue_growth_yoy, pat_growth_yoy             │
│  Step 3 → detect_risk_flags(company_id)                              │
│           8 rule-based checks with severity + description            │
│  Step 4 → search_filings(company_id, query, limit=5)                │
│           Qdrant semantic search over company_filings collection     │
│  Step 5 → get_recent_news(company_id)                                │
│           PostgreSQL cache: headlines + FinBERT sentiment            │
│                                                                      │
│  OUTPUT: 6-section structured report                                 │
│  • Financial Health (period-over-period)                             │
│  • Ratio Analysis (with outlier flagging)                            │
│  • Risk Flags (with severity: high/medium/low)                       │
│  • Filing Insights (excerpts from Qdrant)                            │
│  • Recent News (with sentiment signals)                              │
│  • Explained Simply (plain-language for retail investors)            │
└──────────────────────────────────────────────────────────────────────┘
```

**Risk flag thresholds** (from `src/agents/tools/financial.py`):

| Flag | Trigger | High Severity | Medium |
|---|---|---|---|
| HIGH_LEVERAGE | D/E > 2.0 | > 4.0 | 2.0-4.0 |
| LOW_INTEREST_COVERAGE | < 1.5 | < 1.0 | 1.0-1.5 |
| LIQUIDITY_RISK | Current ratio < 1.0 | — | Always medium |
| NEGATIVE_PROFITABILITY | Net margin < 0 | Always high | — |
| REVENUE_DECLINE | Growth < -10% | < -20% | -10% to -20% |
| PROFIT_DECLINE | PAT growth < -20% | < -40% | -20% to -40% |
| LOW_ROE | ROE < 5% | ROE < 0 | 0-5% |
| HIGH_VALUATION | PE > 80 | — | Always low |

### 2.3 Comparison (`comparison`)

```
┌──────────────────────────────────────────────────────────────────────┐
│  INPUT: 2-5 company_id UUIDs                                         │
│                                                                      │
│  UNIQUE CONSTRAINT: Output MUST be valid JSON inside ```json```      │
│  tags. This is the ONLY sub-agent with a structured output contract. │
│  The React ComparisonWorkspaceView parses the JSON directly to       │
│  render a Recharts comparison table.                                 │
│                                                                      │
│  WORKFLOW: For each company → get_latest_financials + calculate_ratios│
│  Optional: search_filings if user targets specific topics            │
│                                                                      │
│  OUTPUT JSON SCHEMA:                                                 │
│  {                                                                   │
│    "comparison_matrix": [                                            │
│      {"metric": "P/E Ratio", "TCS": "22.4", "INFY": "19.8"},       │
│      {"metric": "ROE", "TCS": "18.5%", "INFY": "22.1%"}            │
│    ],                                                                │
│    "relative_valuation": "Infosys trades at a discount to TCS...",  │
│    "growth_profitability_ranking": "1. INFY 2. TCS...",            │
│    "key_differences": "TCS larger scale; INFY higher margins...",   │
│    "verdict": "Infosys appears undervalued relative to TCS..."      │
│  }                                                                   │
└──────────────────────────────────────────────────────────────────────┘
```

### 2.4 Portfolio (`portfolio`)

```
┌──────────────────────────────────────────────────────────────────────┐
│  INPUT: user_id or portfolio_id                                      │
│                                                                      │
│  WORKFLOW:                                                           │
│  Step 1 → get_user_primary_portfolio(user_id) → portfolio UUID       │
│  Step 2 → get_portfolio_holdings(portfolio_id) → positions list      │
│  Step 3 → calculate_portfolio_metrics(portfolio_id)                  │
│           Allocation %, sector concentration, HHI, beta, Sharpe      │
│  Step 4 → get_recent_news(company_id) × top 5 holdings               │
│                                                                      │
│  OUTPUT: Portfolio Overview → Allocation → Risk Metrics →            │
│          News for Top Holdings → Recommendations → Explained Simply  │
└──────────────────────────────────────────────────────────────────────┘
```

### 2.5 Document Analysis (`doc-insight`)

```
┌──────────────────────────────────────────────────────────────────────┐
│  INPUT: user_id, upload_id, query                                    │
│                                                                      │
│  TWO RETRIEVAL STRATEGIES:                                           │
│  Strategy A: search_user_upload(user_id, upload_id, query)           │
│    → Qdrant vector search within the user_uploads collection         │
│    → Returns: chunk text, page_number, relevance score               │
│    → Best for: "What does the report say about capex?"               │
│                                                                      │
│  Strategy B: parse_pdf / parse_ppt / fetch_url                       │
│    → Direct raw extraction: PyMuPDF + pdfplumber (table-aware)       │
│    → Best for: "Give me the full text from page 34"                  │
│                                                                      │
│  CITATION ENFORCEMENT: Every claim MUST include [Page N] or [Slide N]│
│  The prompt demands this 4 times.                                    │
│                                                                      │
│  OUTPUT: 7-section buy-side analyst report                           │
│  • Document Overview • Performance Summary (with page citations)     │
│  • Hidden Insights & Potential Boom • Investment Strategies          │
│  • Risk Flags • Key Data Points (table with Page Reference column)   │
│  • Explained Simply                                                  │
└──────────────────────────────────────────────────────────────────────┘
```

### 2.6 Thematic Discovery (`thematic-discovery`)

```
┌──────────────────────────────────────────────────────────────────────┐
│  TOOL: thematic_discovery_search(query, limit=15) — SINGLE CALL only │
│  → Global Qdrant search (no company_id filter)                       │
│  → Searches 15 vectors across ALL companies' filings                 │
│  → Aggregates by company → returns name, relevance score, evidence   │
│                                                                      │
│  INVERTS THE SEARCH PATTERN:                                         │
│  Normal: "Find information ABOUT this company"                       │
│  Thematic: "Find companies matching THIS IDEA"                       │
│                                                                      │
│  USES SEMANTIC EMBEDDINGS (nomic-embed-text, 768d):                  │
│  A filing about "500MW solar PV with battery storage" surfaces for   │
│  "renewable energy" even though the exact words don't appear.        │
│  This is meaning-matching, not keyword-matching.                     │
└──────────────────────────────────────────────────────────────────────┘
```

### 2.7 Causal Intelligence (`causal`) — FULLY IMPLEMENTED on this branch

This is the **7th sub-agent**, added on the `feature/enhanceETLAndAI` branch.

```
┌──────────────────────────────────────────────────────────────────────┐
│                  CAUSAL SUB-AGENT                                     │
│                                                                      │
│  NAME: "causal"                                                      │
│  PURPOSE: Hidden pattern detection — world events → commodities      │
│           → sectors → stocks                                         │
│                                                                      │
│  TOOLS (5):                                                          │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │ get_commodity_price_summary(days=7)                           │   │
│  │ → Computes % change for each commodity symbol from the        │   │
│  │   commodity_prices table (populated every 15 min by Celery)   │   │
│  │ → Returns: {symbol: {price, change_pct, direction, name}}    │   │
│  ├──────────────────────────────────────────────────────────────┤   │
│  │ get_recent_geopolitical_events(hours=48, min_confidence=0.6)  │   │
│  │ → Reads pre-classified impact from raw_data JSON in           │   │
│  │   geopolitical_events table (populated hourly via GDELT)      │   │
│  │ → Falls back to EventImpactClassifier.classify() for legacy   │   │
│  ├──────────────────────────────────────────────────────────────┤   │
│  │ get_classified_news_impact(limit=10)                          │   │
│  │ → Queries classified_news table for commodity/sector           │   │
│  │   impact classification (supply/demand, direction)            │   │
│  ├──────────────────────────────────────────────────────────────┤   │
│  │ get_portfolio_causal_analysis(portfolio_id)                   │   │
│  │ → Cache-first: reads CausalInsight table (4h TTL)             │   │
│  │ → Cache miss: computes fresh via CausalService.analyze_       │   │
│  │   portfolio() which cross-references holdings → sectors →     │   │
│  │   SECTOR_COMMODITY_MAP → checks commodity % changes ≥3% →     │   │
│  │   considers SectorExposure.impact_direction → saves insights  │   │
│  ├──────────────────────────────────────────────────────────────┤   │
│  │ get_market_hidden_patterns()                                  │   │
│  │ → Cross-source pattern detection:                             │   │
│  │   Pattern 1: commodity volatility (≥4% moves → affected       │   │
│  │     sectors via get_affected_sectors())                       │   │
│  │   Pattern 2: sector momentum from classified news sentiment   │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                                                      │
│  PROMPT STRATEGY:                                                     │
│  "Look for correlations between commodity movements (>3%),           │
│   geopolitical events in commodity-rich regions, and news with        │
│   sector-specific impacts. Build causal chains:                      │
│   Event → Commodity → Sector → Company.                               │
│   Show confidence levels. Present findings actionable."              │
└──────────────────────────────────────────────────────────────────────┘
```

### 2.8 Interview Q&A — Sub-Agents

**Q: "How does the doc-insight sub-agent enforce page-level citations?"**

The prompt demands citations in four separate places: the Performance Summary section template includes `[Page N]` markers, the Hidden Insights section says "each insight must reference the source page," the Key Data Points table has a mandatory "Page Reference" column, and the closing instruction repeats the rule. The tool layer provides the raw material — `search_user_upload` returns chunks with `page_number` from the Qdrant payload, `parse_pdf` returns page-numbered text. The agent's job is to connect claims to page numbers. This works because the ETL pipeline (`DocumentProcessor._parse_pdf()`) assigns a `page_number` to every extracted page, and `_chunk_pages()` inherits that number into each chunk. When Qdrant returns a chunk, the page number is in the payload. The agent sees it and cites it.

**Q: "Why do you store data in both Qdrant and PostgreSQL? Isn't that duplication?"**

They store different things for different purposes. PostgreSQL stores **structured entities** — companies, portfolios, users, financial statements, chat messages. These require ACID transactions, foreign key constraints, and complex SQL JOINs. Qdrant stores **embeddings + chunk text + metadata** — 768-dimensional vectors used for approximate nearest neighbor search. A query like "show me all holdings in portfolio X sorted by value" must hit PostgreSQL (relational query). A query like "find filing excerpts about capex plans" must hit Qdrant (semantic similarity search). The text in Qdrant is a chunk of a filing; the filing metadata (company_id, filing_type, filing_date) is in PostgreSQL. They overlap on IDs (company_id, filing_id) to enable joining — Qdrant finds relevant chunks, PostgreSQL provides the surrounding structured context. This is standard RAG architecture, not duplication.

**Q: "How does citing sources work end-to-end? Walk me through a document query."**

User uploads an annual report PDF → `DocumentProcessor.process()` extracts pages with `page_number` → chunks the text (inheriting `page_number`) → generates nomic-embed-text embeddings → upserts into Qdrant `user_uploads` collection with `page_number` in the payload. User asks "What was the revenue growth?" → Orchestrator routes to `doc-insight` → agent calls `search_user_upload(user_id, upload_id, "revenue growth")` → `VectorService.search_user_upload()` embeds the query, searches Qdrant with a filter on `user_id` AND `upload_id`, returns chunks with `text`, `score`, and `page_number` → agent writes "Revenue grew 18% YoY to ₹45,200 Cr [Page 12]" → orchestator preserves this → frontend renders the markdown, and `[Page 12]` appears inline in the response. The frontend also shows a Sources bar listing tools used (e.g., "search user upload"). The key design: page numbers travel from PDF extraction → Qdrant payload → tool output → LLM prompt → LLM response → markdown rendering. The entire pipeline preserves provenance.

**Q: "What does the causal sub-agent do that the other sub-agents can't?"**

It connects events across domains that the other sub-agents treat in isolation. Company-analysis tells you a company's PE ratio. News-sentiment tells you headlines are bullish. Portfolio tells you your allocation. But none of them can say: "Natural gas prices spiked 4.2% this week because of a Russia pipeline disruption detected by GDELT 36 hours ago, which will increase fertilizer input costs, which affects your holding in Coromandel International with an estimated 2-3 week lag before the impact shows in the stock price." That requires combining commodity price data (from `commodity_prices`), geopolitical events (from `geopolitical_events` via GDELT), sector-to-commodity exposure mappings (from `sector_exposures`), and portfolio holdings (from `portfolio_holdings`) — all cross-referenced against pre-seeded causal chains. The causal sub-agent is the only one that does multi-source correlation and causal chain construction.

---

## AREA 3 — THE CAUSAL INTELLIGENCE SYSTEM (FULLY IMPLEMENTED)

### 3.1 What It Is and What It Does

The causal intelligence system answers: **"What's happening beneath the surface that isn't visible from individual data points alone?"** It detects hidden patterns by correlating across three data domains — commodity prices, geopolitical events, and classified news — and connecting them to sector and stock impacts.

```
┌──────────────────────────────────────────────────────────────────────┐
│                  CAUSAL INTELLIGENCE ARCHITECTURE                     │
│                                                                      │
│  DATA INGESTION (Celery ETL, runs continuously)                      │
│  ┌──────────────┐  ┌──────────────────┐  ┌──────────────────┐       │
│  │ Commodity    │  │ Geopolitical     │  │ News             │       │
│  │ Prices       │  │ Events (GDELT)   │  │ Classification   │       │
│  │              │  │                  │  │                  │       │
│  │ OilPriceAPI  │  │ GDELTFreeClient  │  │ RSS → FinBERT    │       │
│  │ Commodity    │  │ → queries 3      │  │ → NewsClassifier │       │
│  │ PriceAPI     │  │   topics hourly  │  │ → classified_    │       │
│  │ → every 15m  │  │ → EventImpact    │  │   news table     │       │
│  │ → commodity  │  │   Classifier     │  │                  │       │
│  │   _prices    │  │ → geopolitical   │  │                  │       │
│  │   table      │  │   _events table  │  │                  │       │
│  └──────┬───────┘  └────────┬─────────┘  └────────┬─────────┘       │
│         │                   │                     │                  │
│         └───────────────────┼─────────────────────┘                  │
│                             ▼                                        │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │              CAUSAL SERVICE (CausalService)                   │   │
│  │                                                              │   │
│  │  get_commodity_changes(days=7)                                │   │
│  │  → For each commodity symbol, compare latest vs N-days-ago   │   │
│  │  → Returns: {symbol: {price, change_pct, direction, name}}   │   │
│  │                                                              │   │
│  │  analyze_portfolio(portfolio_id)                              │   │
│  │  → For each holding → company → sector                        │   │
│  │  → Look up SECTOR_COMMODITY_MAP[sector] → relevant commodities│   │
│  │  → For each commodity, check if |change_pct| ≥ 3%            │   │
│  │  → Consider SectorExposure.impact_direction to determine      │   │
│  │    if the impact is positive or negative                      │   │
│  │  → Compute confidence = min(0.9, 0.5 + |change_pct|/100)     │   │
│  │  → Return list of insight dicts                               │   │
│  │                                                              │   │
│  │  get_recent_volatile_commodities(threshold=3.0)               │   │
│  │  → Filters commodities with |change_pct| ≥ threshold          │   │
│  │  → Sorted by magnitude descending                             │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                                                      │
│  STATIC KNOWLEDGE (seeded at startup)                                │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │ SECTOR_COMMODITY_MAP (in causal_service.py)                   │   │
│  │ • Oil & Gas → [WTI, BRENT, NATURAL_GAS]                      │   │
│  │ • Aviation → [WTI, JET_FUEL]                                  │   │
│  │ • Fertilizer → [NATURAL_GAS]                                  │   │
│  │ • Sugar → [sugar_11]                                          │   │
│  │ • Jewellery → [XAU]                                           │   │
│  │ • Metals & Mining → [copper, XAG]                             │   │
│  │ • Automobile → [WTI]                                          │   │
│  │ • Power → [COAL, NATURAL_GAS]                                  │   │
│  │ • Transportation → [WTI, DIESEL]                               │   │
│  │ • Chemicals → [WTI, NATURAL_GAS]                               │   │
│  │ (plus more from sector_exposures table)                        │   │
│  ├──────────────────────────────────────────────────────────────┤   │
│  │ EVENT_COMMODITY_MAP (in causal_service.py)                    │   │
│  │ • middle_east_conflict → WTI, BRENT (direction: increase)     │   │
│  │ • russia_ukraine_tension → NATURAL_GAS, WTI, WHEAT           │   │
│  │ • brazil_drought → sugar_11, coffee, corn                    │   │
│  │ • india_monsoon_failure → wheat, rice, sugar_11              │   │
│  │ • us_china_tension → copper, XAU (direction: uncertain)      │   │
│  │ • fed_rate_hike → XAU (direction: decrease)                   │   │
│  ├──────────────────────────────────────────────────────────────┤   │
│  │ Pre-seeded CausalChain rows (12 chains)                        │   │
│  │ Example:                                                      │   │
│  │ Name: "Middle East Conflict → Oil → Aviation"                 │   │
│  │ Trigger: geopolitical_event / middle_east_conflict             │   │
│  │ Hop1: commodity / WTI_USD / causes_increase                   │   │
│  │ Hop2: commodity / JET_FUEL_USD / pass_through                  │   │
│  │ Hop3: sector / Aviation / margin_pressure                     │   │
│  │ Confidence: 0.80                                               │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                                                      │
│  AGENT TOOLS (exposed to causal sub-agent)                           │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │ get_commodity_price_summary(days=7) → real-time price changes │   │
│  │ get_recent_geopolitical_events(hours=48) → pre-classified     │   │
│  │ get_classified_news_impact(limit=10) → supply/demand news     │   │
│  │ get_portfolio_causal_analysis(portfolio_id) → cache-first     │   │
│  │ get_market_hidden_patterns() → cross-source correlation       │   │
│  └──────────────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────────────┘
```

### 3.2 The 6 Database Tables That Power It

```
commodity_prices                    geopolitical_events
┌──────────────────────────┐       ┌──────────────────────────────┐
│ symbol: WTI_USD          │       │ event_id: "GDELT-12345"      │
│ name: "WTI Crude Oil"    │       │ title: "Pipeline disruption" │
│ price: 85.30             │       │ summary: "Russia gas..."     │
│ change: +2.40            │       │ event_date: 2025-06-15       │
│ change_pct: +2.89        │       │ country: "RU"                │
│ currency: USD            │       │ category: "conflict"         │
│ source: OilPriceAPI      │       │ goldstein_scale: -4.2        │
│ timestamp: 2025-06-15    │       │ confidence: 0.85             │
└──────────────────────────┘       │ raw_data: {impact: {...}}    │
                                   └──────────────────────────────┘

causal_chains                      sector_exposures
┌──────────────────────────┐       ┌──────────────────────────────┐
│ name: "ME→Oil→Aviation"  │       │ sector: "Aviation"           │
│ trigger_type: geopolit   │       │ commodity: "WTI_USD"         │
│ trigger: middle_east     │       │ dependency_type: "input_cost"│
│ hop1: commodity/WTI      │       │ impact_direction: "negative" │
│ hop2: commodity/JET_FUEL │       │ impact_magnitude: "high"     │
│ hop3: sector/Aviation    │       │ affected_companies: [INDIGO] │
│ confidence: 0.80         │       └──────────────────────────────┘
└──────────────────────────┘

causal_insights                    classified_news
┌──────────────────────────┐       ┌──────────────────────────────┐
│ portfolio_id: uuid       │       │ title: "Oil surges on..."    │
│ company_id: uuid         │       │ commodity: "WTI_USD"         │
│ title: "WTI Impact..."   │       │ sector: "Aviation"           │
│ trigger_event: "+4.2%"   │       │ impact_type: "supply_shock"  │
│ commodity: WTI_USD       │       │ impact_direction: "negative" │
│ impact_direction: neg    │       │ classification_confidence:0.8│
│ explanation: "WTI..."    │       └──────────────────────────────┘
│ recommendation: "Monitor"│
│ confidence: 0.72         │
│ generated_at: timestamp  │
│ expires_at: +24h         │
└──────────────────────────┘
```

### 3.3 GDELT Integration — How Geopolitical Events Flow In

```
┌──────────────────────────────────────────────────────────────────────┐
│                    GDELT INTEGRATION PIPELINE                         │
│                                                                      │
│  STEP 1: Celery task monitor_geopolitical_events (runs every hour)   │
│                                                                      │
│  GDELTFreeClient (free tier, no auth required)                        │
│  → Queries api.gdeltproject.org/api/v2/doc/doc                       │
│  → 3 search queries every cycle:                                     │
│     "oil price conflict Middle East"                                  │
│     "Russia Ukraine natural gas supply"                               │
│     "commodity supply disruption"                                     │
│                                                                      │
│  STEP 2: EventImpactClassifier.classify()                             │
│  → Keyword-matches event title/summary/country against 8 patterns:   │
│    middle_east | russia_ukraine | us_china | india                   │
│    brazil_weather | fed_rates | europe_energy | shipping             │
│  → Returns EventImpact(commodity, direction, magnitude, sectors,     │
│    confidence)                                                        │
│  → Stored in event.raw_data["impact"] for instant retrieval          │
│                                                                      │
│  STEP 3: Persist to geopolitical_events table                        │
│  → Columns: event_id, title, summary, country, category,             │
│    goldstein_scale, confidence, raw_data (JSON with impact)          │
│                                                                      │
│  GOLDSTEIN SCALE (-10 to +10):                                       │
│  -10 ═══════════ 0 ═══════════ +10                                   │
│   Conflict      Neutral      Cooperation                             │
│                                                                      │
│  STEP 4: Agent reads pre-classified impact                           │
│  get_recent_geopolitical_events() → reads raw_data["impact"]         │
│  → No re-classification at query time (impact is pre-computed)       │
│  → Falls back to EventImpactClassifier for legacy events              │
└──────────────────────────────────────────────────────────────────────┘
```

### 3.4 How News Gets Classified for Causal Impact

```
┌──────────────────────────────────────────────────────────────────────┐
│                    NEWS CLASSIFICATION PIPELINE                       │
│                                                                      │
│  RSS Feeds (Google News, Reuters, Yahoo Finance)                      │
│       │                                                              │
│       ▼                                                              │
│  FinBERT (ProsusAI/finbert) → positive/negative/neutral              │
│       │                                                              │
│       ▼                                                              │
│  NewsClassifier.classify(news) — new on this branch                  │
│  → Matches news title/summary against:                               │
│    • Commodity keywords: "oil", "crude", "natural gas", "gold", etc  │
│    • Sector keywords: "aviation", "fertilizer", "banking", etc        │
│    • Impact type keywords: "supply disruption" → supply_shock         │
│      "demand surge" → demand_surge                                    │
│      "price hike" → price_increase                                    │
│  → Returns NewsImpact(commodity, sector, impact_type, direction,      │
│    confidence)                                                        │
│       │                                                              │
│       ▼                                                              │
│  Stored in classified_news table                                     │
│  → commodity, sector, impact_type, impact_direction,                 │
│    classification_confidence                                          │
│                                                                      │
│  Agent reads via get_classified_news_impact()                         │
│  → Returns pre-classified news with commodity/sector tags            │
│  → Used by causal sub-agent for correlation with price data           │
└──────────────────────────────────────────────────────────────────────┘
```

### 3.5 How Portfolio Causal Analysis Works End-to-End

```
User asks: "What hidden risks are in my portfolio?"

1. Orchestrator routes to causal sub-agent
   → task_subagent(name="causal", task="Analyze hidden patterns...")

2. Causal agent calls get_portfolio_causal_analysis(portfolio_id)

3. Cache check: CausalInsight table, generated within last 4 hours?
   YES → return cached insights
   NO  → compute fresh:

4. CausalService.analyze_portfolio(portfolio_id):
   
   For each holding in portfolio:
     company = DB query → get company.sector
     relevant_commodities = SECTOR_COMMODITY_MAP[sector]
     
     For each commodity:
       change_pct = get_commodity_changes(days=7)[commodity]
       
       IF |change_pct| ≥ 3%:
         exposure = query SectorExposure(sector, commodity)
         
         Determine impact_direction:
           IF change_pct > 0 AND exposure.impact_direction == "negative"
             → impact_direction = "negative" (commodity up, costs up = bad)
           IF change_pct > 0 AND exposure.impact_direction == "positive"  
             → impact_direction = "positive" (commodity up, revenue up = good)
         
         confidence = min(0.9, 0.5 + |change_pct| / 100)
         
         insight = {
           company_name, ticker, sector,
           commodity, commodity_name, price_change_pct,
           impact_direction, confidence,
           trigger: "WTI Crude Oil moved up 4.2%"
         }

5. save_insights() → persist to CausalInsight table (24h expiry)
   → explanation: "WTI Crude Oil prices have increased by 4.2%..."
   → recommendation: "Monitor for potential headwinds - consider hedging"

6. Agent synthesizes:
   "Hidden Pattern Detected:
    
    Natural Gas has spiked 4.2% in the past week. This correlates with
    the Russia pipeline disruption detected 36 hours ago by GDELT
    (Goldstein score: -4.2).
    
    Causal chain: Pipeline disruption → Reduced gas supply → Higher
    fertilizer production costs → Your holding in Coromandel
    International (Fertilizer sector) faces margin pressure.
    
    Estimated 2-3 week lag before impact appears in the stock.
    Confidence: 72%
    
    Recommendation: Monitor for potential headwinds."
```

### 3.6 Concrete Example: Crude Oil Spike Impact Chain

```
TRIGGER: WTI Crude Oil +15% ($80 → $92) — detected by commodity_sync_task

┌──────────────────────────────────────────────────────────────────┐
│  PATH 1: Oil & Gas UPSTREAM (positive)                           │
│  ─────────────────────────────────────                            │
│  WTI_USD +15% → Oil & Gas sector (revenue_driver)                │
│  → Impact: POSITIVE | Confidence: 0.85                           │
│  → ONGC (upstream producer): higher realizations                 │
│  → Oil India: benefits from crude price increase                 │
├──────────────────────────────────────────────────────────────────┤
│  PATH 2: Aviation (negative)                                     │
│  ───────────────────────────                                     │
│  WTI_USD +15% → JET_FUEL_USD (pass_through) → Aviation sector    │
│  (margin_pressure) → Impact: NEGATIVE | Confidence: 0.80         │
│  → IndiGo: ATF is ~40% of operating costs                        │
│  → SpiceJet: unhedged fuel exposure                              │
├──────────────────────────────────────────────────────────────────┤
│  PATH 3: Paint/Chemicals (negative)                              │
│  ─────────────────────────────────                                │
│  WTI_USD +15% → Chemicals sector (input_cost_increase)           │
│  → Impact: NEGATIVE | Confidence: 0.75                           │
│  → Asian Paints: TiO₂ and solvents are crude derivatives         │
│  → Berger Paints: raw material cost pressure                     │
├──────────────────────────────────────────────────────────────────┤
│  PATH 4: Automobile (indirect negative)                          │
│  ──────────────────────────────────────                           │
│  WTI_USD +15% → Automobile sector (indirect)                     │
│  → Impact: NEGATIVE (weak) | Confidence: 0.65                    │
│  → Maruti Suzuki: if petrol/diesel prices rise, demand impact     │
└──────────────────────────────────────────────────────────────────┘

These 4 paths are pre-seeded as CausalChain rows in seed_causal_data.py
and enriched at runtime with real-time price data from commodity_prices.
```

### 3.7 Interview Q&A — Causal Intelligence

**Q: "How does the causal system work? Walk me through the full pipeline."**

It has three layers. Layer 1 is data ingestion — `sync_commodity_prices` runs every 15 minutes pulling from OilPriceAPI (WTI, Brent, Natural Gas, Diesel, Gasoline, Coal) and CommodityPriceAPI (gold, silver, wheat, sugar, copper, corn, coffee, cotton). `monitor_geopolitical_events` runs hourly querying GDELT's free API for three topics: Middle East oil conflicts, Russia-Ukraine energy supply, and commodity supply disruptions. Each event is classified by `EventImpactClassifier` using keyword matching against 8 pattern groups and the pre-classified impact is stored in the event's `raw_data` JSON. News articles flow through FinBERT for sentiment then through `NewsClassifier` for commodity/sector impact tagging. Layer 2 is the `CausalService` — `analyze_portfolio()` cross-references each portfolio holding's sector against `SECTOR_COMMODITY_MAP`, checks for commodity price changes exceeding 3%, considers the `SectorExposure.impact_direction` to determine whether the impact is positive or negative, and computes a confidence score. Results are cached in `CausalInsight` with a 4-hour TTL. Layer 3 is the agent interface — 5 tools expose this to the `causal` sub-agent, which the orchestrator routes to when users ask about "hidden patterns" or "what's not obvious." The agent correlates across all three data sources and builds causal chains from trigger event to commodity to sector to specific stock.

**Q: "How does GDELT data actually get into the system and used?"**

We use the GDELT free tier — no API key required. The `GDELTFreeClient` queries `api.gdeltproject.org/api/v2/doc/doc` with three search queries every hour: oil/conflict/Middle East, Russia/Ukraine/gas supply, and commodity/supply disruption. Each result comes back with title, summary, URL, and source country. We classify it using `EventImpactClassifier` which does keyword matching — it checks the event text against 8 predefined pattern groups (middle_east, russia_ukraine, us_china, india, brazil_weather, fed_rates, europe_energy, shipping). A Middle East event mentioning "Iran" and "oil" gets classified as `EventImpact(commodity="WTI_USD", direction="increase", magnitude="high")`. This pre-classified impact is stored in the `raw_data` JSON column of the `geopolitical_events` table. When the causal agent calls `get_recent_geopolitical_events()`, it reads the pre-classified impact directly — no re-classification at query time. The Goldstein scale is also stored (from GDELT) but not currently used in computation — it's available for future quantitative scoring. For authenticated GDELT access, we have `GDELTClient` targeting the Cloud API with CAMEO taxonomy support, but the free tier covers our current needs.

**Q: "What are the pre-seeded causal chains and how do they work?"**

`seed_causal_data.py` seeds 12 causal chains into the `causal_chains` table. Each chain is a 3-hop path: trigger → commodity → intermediate → sector. For example, "Middle East Conflict → Oil → Aviation" has `trigger_type=geopolitical_event`, `trigger_value=middle_east_conflict`, `hop1` is `commodity/WTI_USD/causes_increase`, `hop2` is `commodity/JET_FUEL_USD/pass_through`, `hop3` is `sector/Aviation/margin_pressure`, with `confidence=0.80`. Another: "Russia/Ukraine → Natural Gas → Fertilizer" with `confidence=0.75`. These chains serve as templates — at runtime, the CausalService checks if the trigger condition is active (e.g., are there recent middle_east_conflict events? Is WTI up significantly?) and if so, propagates impact along the chain. The chains are relational (in PostgreSQL) not a NetworkX graph — traversal is SQL queries joining across `causal_chains`, `sector_exposures`, and `commodity_prices` tables. The 19 `sector_exposures` rows provide the fine-grained sector-to-commodity mappings with impact direction and magnitude.

**Q: "How is the causal system different from just asking the LLM about macro impacts?"**

An LLM has general knowledge that "oil prices affect airlines" and might even estimate the magnitude. But it doesn't know the current WTI price, doesn't know it moved 4.2% in the last 7 days, doesn't know GDELT detected a specific pipeline disruption 36 hours ago with a Goldstein score of -4.2, doesn't know the user holds IndiGo at 8.3% of their portfolio, and can't cross-reference that IndiGo's sector exposure has `impact_direction=negative` with `impact_magnitude=high`. Our causal system provides grounded, real-time, quantitative answers: "Natural gas spiked 4.2% correlating with GDELT event #12345 (confidence 0.85). This affects your Coromandel International holding (Fertilizer sector, input cost exposure: high). Estimated impact lag: 2-3 weeks. Confidence: 72%." The LLM provides the narrative synthesis; the causal system provides the grounded quantitative foundation. They complement each other — the agent calls the causal tools, gets structured impact data, then the LLM writes the human-readable explanation.

---

## AREA 4 — RAG AND SOURCE CITATIONS: HOW DATA GETS CITED

### 4.1 The Two ETL Pipelines — One With Page Numbers, One Without

```
┌──────────────────────────────────────────────────────────────────────┐
│                PIPELINE A: COMPANY FILINGS (NSE/BSE/IR)               │
│                                                                      │
│  Crawl (NSE/BSE APIs + IR page probing)                              │
│    → Download PDF/PPT/XLSX → SHA-256 dedup → store in uploads/       │
│    → Parse with pdfplumber (table-aware extraction)                  │
│    → SemanticChunker: chunks by 512 tokens, 50 overlap               │
│    → Chunks get metadata: company_id, filing_id, filing_type,        │
│      filing_date, document_type, section (if detected)               │
│    → NO PAGE NUMBERS (SemanticChunker operates on token windows)     │
│    → nomic-embed-text → 768d embeddings → Qdrant company_filings     │
│                                                                      │
│  TOOL: search_filings(company_id, query)                             │
│  → Qdrant search with company_id filter                              │
│  → Returns: text, score, filing_id, filing_type, filing_date         │
│  → page_number is always None for company filings                    │
├──────────────────────────────────────────────────────────────────────┤
│                PIPELINE B: USER UPLOADS                               │
│                                                                      │
│  User uploads PDF/PPT → DocumentProcessor.process()                  │
│    → _parse_pdf(): extracts each page → {page_number, title, text}   │
│    → _parse_pptx(): extracts each slide → {page_number, title, text} │
│    → _chunk_pages(): chunks text, each chunk INHERITS page_number    │
│    → _upsert_chunks(): Qdrant payload includes page_number           │
│                                                                      │
│  Qdrant user_uploads collection — payload:                           │
│  {user_id, upload_id, text, page_number, slide_title, chunk_index}   │
│                                                                      │
│  TOOL: search_user_upload(user_id, upload_id, query)                 │
│  → Qdrant search filtered by user_id AND upload_id                   │
│  → Returns: text, score, page_number, slide_title                    │
└──────────────────────────────────────────────────────────────────────┘
```

**Key insight**: Page-level citations work for user uploads because the document processor assigns `page_number` at extraction time and preserves it through chunking → embedding → Qdrant storage → tool output → LLM prompt → LLM response. Company filings don't have pages because the `SemanticChunker` works on token windows, not PDF page boundaries. This is a known gap — adding page tracking to the company filings ETL would require the crawler/parser to preserve page boundaries during chunking.

### 4.2 How Page Citations Travel Through the System

```
PDF UPLOAD
    │
    ▼
DocumentProcessor._parse_pdf()
    │  Each page: {"page_number": 12, "text": "Revenue grew 18% YoY to ₹45,200 Cr..."}
    ▼
DocumentProcessor._chunk_pages()
    │  Chunk: {"page_number": 12, "text": "Revenue grew 18% YoY to ₹45,200 Cr...", ...}
    ▼
DocumentProcessor._upsert_chunks()
    │  Qdrant payload: {page_number: 12, text: "Revenue grew 18%...", ...}
    ▼
VectorService.search_user_upload()
    │  Returns: {"text": "Revenue grew 18%...", "score": 0.92, "page_number": 12}
    ▼
doc-insight agent prompt receives search results
    │  Sees: "Revenue grew 18% YoY to ₹45,200 Cr [from chunk on page 12]"
    ▼
LLM writes response per prompt instructions
    │  "Revenue grew 18% YoY to ₹45,200 Cr [Page 12]"
    ▼
Orchestrator synthesizes (preserves citations)
    │
    ▼
Frontend: ReactMarkdown renders [Page 12] inline in the message body
    + Sources bar shows: "search user upload"
```

### 4.3 Why Data Is in Both Qdrant and PostgreSQL

This is **not duplication** — it's specialization:

```
┌──────────────────────────────────────────────────────────────────────┐
│  PostgreSQL (Source of Truth)         Qdrant (Vector Store)           │
│  ─────────────────────────────        ────────────────────            │
│                                                                      │
│  Stores:                              Stores:                        │
│  • Companies (name, ticker, sector)   • 768d embedding vectors       │
│  • Filings (metadata: type, date)     • Chunk text (for retrieval)   │
│  • Financial statements               • Payload metadata:             │
│  • Portfolios, holdings                 company_id, filing_id,       │
│  • Users, chat sessions, messages       filing_type, filing_date,    │
│  • Commodity prices                     page_number (user uploads)   │
│  • Geopolitical events                                              │
│  • Causal chains, insights, exposures │                              │
│  • Classified news                    │                              │
│                                       │                              │
│  Operations:                          │  Operations:                  │
│  • SELECT with JOINs across tables   │  • ANN search (top-K nearest) │
│  • INSERT/UPDATE with transactions   │  • Cosine similarity scoring  │
│  • Aggregations (SUM, AVG, COUNT)    │  • Payload filtering during   │
│  • Foreign key constraints           │    search (filter by           │
│  • ACID guarantees                    │    company_id while doing     │
│                                       │    vector search)             │
│                                       │                              │
│  Example query:                       │  Example query:               │
│  "Show all holdings in portfolio X    │  "Find filing chunks about    │
│   with current value > ₹1 lakh,       │   capex plans for company Y"  │
│   sorted by weight"                   │                               │
│                                       │                              │
│  Why not pgvector?                    │  Why not just Qdrant?         │
│  pgvector CAN do vector search but    │  Qdrant CAN'T do JOINs,       │
│  Qdrant has better HNSW indexing,     │  transactions, foreign keys,  │
│  native payload filtering during      │  or complex aggregations      │
│  search, and efficient batch ops      │  across entity types          │
└──────────────────────────────────────────────────────────────────────┘
```

The two stores complement each other via shared IDs. `company_id` exists in both PostgreSQL's `companies` table AND in every Qdrant payload in `company_filings`. When a user asks "show me TCS filings about AI," the system: (1) resolves "TCS" → UUID via PostgreSQL, (2) searches Qdrant with `company_id=UUID` filter + "AI" query embedding, (3) returns relevant chunks with filing metadata, (4) optionally enriches with structured financial data from PostgreSQL for the full picture. The text in Qdrant is for retrieval; the structured data in PostgreSQL is for computation and context.

### 4.4 How the Frontend Displays Sources

From `frontend/src/features/chat/ChatView.tsx`:

```
┌──────────────────────────────────────────────────────────────────────┐
│  Chat Message Bubble                                                 │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                                                              │   │
│  │  Revenue grew 18% YoY to ₹45,200 Cr [Page 12].              │   │
│  │  The company's operating margin expanded to 24.5%...         │   │
│  │                                                              │   │
│  └──────────────────────────────────────────────────────────────┘   │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │  Sources  ┌─────────────┐ ┌──────────────┐ ┌───────────────┐ │   │
│  │           │get_latest   │ │calculate     │ │search user    │ │   │
│  │           │_financials  │ │_ratios       │ │upload         │ │   │
│  │           └─────────────┘ └──────────────┘ └───────────────┘ │   │
│  └──────────────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────────────┘
```

Two mechanisms display provenance:
1. **Inline citations**: `[Page N]` and `[Slide N]` are part of the LLM's markdown output. ReactMarkdown renders them directly in the message body. The user sees exactly where each claim came from.
2. **Sources bar**: The frontend extracts tool names from the API response and displays them as clickable tags below the message. Each tag shows which tool was called during the analysis.

### 4.5 Interview Q&A — RAG and Citations

**Q: "How does page-level citation actually work? Walk me through the full pipeline."**

It starts at extraction. `DocumentProcessor._parse_pdf()` uses PyMuPDF + pdfplumber to extract each page, assigning a sequential `page_number`. Each page becomes a dict: `{page_number: 12, text: "Revenue grew 18%..."}`. The chunker splits long pages but preserves the `page_number` in every chunk. When chunks are upserted into Qdrant's `user_uploads` collection, the payload includes `page_number` alongside `text`, `user_id`, `upload_id`, and `chunk_index`. When `VectorService.search_user_upload()` queries Qdrant, the results include `page_number` alongside the chunk text and relevance score. The `doc-insight` sub-agent receives these results and its system prompt demands four times that every factual claim must cite `[Page N]` or `[Slide N]`. The LLM writes "Revenue grew 18% YoY to ₹45,200 Cr [Page 12]" — the citation is embedded in the markdown. The orchestrator preserves sub-agent output verbatim, and the frontend renders the markdown with citations appearing inline. The full provenance chain is: PDF page → page_number in chunk → Qdrant payload → tool output → LLM response → markdown rendering. No step drops the citation metadata.

**Q: "Why are page numbers only tracked for user uploads and not company filings?"**

The `SemanticChunker` for company filings operates on token windows (512 tokens, 50 overlap) rather than PDF page boundaries. It receives raw extracted text from the filing parser and chunks it semantically by detecting financial section headers. At no point does it track which page a chunk came from. The fix would require the crawler/parser layer to preserve page boundaries — either by marking page breaks in the extracted text before passing to the chunker, or by chunking per-page rather than per-token-window. User uploads track pages because `DocumentProcessor._parse_pdf()` extracts page-by-page (each page becomes a separate dict) and the chunker inherits the page number. The company filings pipeline could adopt the same approach but hasn't yet — it's a known enhancement opportunity.

**Q: "Why store data in both Qdrant and PostgreSQL? Why not just one?"**

Because they solve fundamentally different problems. PostgreSQL handles "show me all holdings in portfolio X sorted by value" — a relational query requiring a JOIN across `portfolios`, `holdings`, and `companies` tables with sorting, filtering, and aggregation. Qdrant handles "find the 5 most semantically similar chunks to 'renewable energy capex plans' across all of TCS's filings" — an approximate nearest neighbor search across 768-dimensional vectors. PostgreSQL CAN do vector search with pgvector, but Qdrant's HNSW indexing, native payload filtering during search, and batch operation efficiency make it the right specialized tool. Qdrant CAN'T do complex JOINs or ACID transactions across multiple entity types. The two complement each other through shared IDs — Qdrant returns chunks with `company_id` in the payload, and PostgreSQL provides the structured company data for that ID. This is the standard RAG architecture, not duplication.

---

## AREA 5 — TECH STACK AND ARCHITECTURE DECISIONS

### 5.1 Why Pure LangGraph Over deepagents

See Area 0 for the full explanation. In summary: Groq model compatibility required custom tool node wrappers, routing transparency was critical for debugging, and memory needs were simple enough for flat files. We traded ~400 lines of graph plumbing for full control and debuggability.

### 5.2 Tech Stack Decision Matrix

```
LAYER            │ CHOSEN            │ REJECTED          │ PRIMARY REASON
─────────────────┼───────────────────┼───────────────────┼───────────────────────
Language         │ Python 3.12       │ Java, Node.js     │ AI/ML ecosystem
API Framework    │ FastAPI           │ Flask, Django     │ Async-native (asyncio)
Agent Framework  │ LangGraph (pure)  │ deepagents,       │ Full control, Groq compat
                 │                   │ AutoGen, CrewAI   │
Primary DB       │ PostgreSQL 15     │ MongoDB           │ Relational data model
Vector DB        │ Qdrant            │ Pinecone, pgvector│ Self-hosted, HNSW
Cache/Broker     │ Redis 7           │ RabbitMQ          │ Celery native, simple
LLM Default      │ Ollama (local)    │ OpenAI (paid)     │ Zero cost, privacy
                 │ deepseek-r1:8b    │                   │
Embeddings       │ nomic-embed-text  │ OpenAI ada-002    │ Local, 768d, fast
                 │ (Ollama)          │                   │
Sentiment        │ FinBERT           │ VADER, GPT-based  │ Financial domain NL
                 │ (ProsusAI)        │                   │
Doc Parsing      │ pdfplumber +      │ PyPDF2, Apache    │ Table-aware extraction
                 │ PyMuPDF           │ Tika              │
Task Queue       │ Celery + Redis    │ Dramatiq, SQS     │ Mature, battle-tested
Frontend FW      │ React 19 + Vite 6 │ Next.js, Vue      │ SPA (no SSR needed)
Styling          │ Tailwind CSS v4   │ MUI, styled-comp  │ Utility-first, theming
Charts           │ Recharts 3        │ D3, Chart.js      │ React-native comp.
Infrastructure   │ Docker Compose    │ Bare metal        │ Reproducible env
GDELT Client     │ GDELT Free API    │ GDELT Cloud       │ No auth required
Commodity Data   │ OilPriceAPI +     │ FRED only         │ Real-time + metals/ag
                 │ CommodityPriceAPI │                   │
```

### 5.3 Key Configuration (from `config.py`)

```python
# LLM — provider-switchable
llm_provider: str = "ollama"          # ollama | openai | groq | deepseek
ollama_model: str = "deepseek-r1:8b" # local, free, unlimited
groq_model: str = "moonshotai/kimi-k2-instruct"  # free tier
openai_model: str = "gpt-4o-mini"    # fallback paid

# Embeddings
embedding_provider: str = "ollama"    # ollama | openai
embedding_model: str = "nomic-embed-text"
embedding_dim: int = 768

# Agent config
deep_agent_max_steps: int = 6         # max ReAct cycles
llm_temperature: float = 0.3          # deterministic enough

# News NLP
news_sentiment_model: str = "ProsusAI/finbert"

# External APIs
fmp_api_key, fred_api_key, oil_price_api_key, commodity_price_api_key

# Celery ETL
celery_broker_url: str = "redis://localhost:6379/0"
```

---

## AREA 6 — POTENTIAL IMPROVEMENTS AND EXTENSIONS

### 6.1 Architectural Weaknesses

| Weakness | Problem | Fix |
|---|---|---|
| **Singleton agent** | All users share same model + tools. No A/B testing, no tier-based models. | Per-user agent factory with model selection by user tier |
| **In-memory checkpointer** | `MemorySaver` loses conversation state on restart | `PostgresSaver` (supported natively) |
| **No authentication** | UUID in localStorage — forgeable | JWT with PyJWT + FastAPI middleware |
| **Flat message state** | Sub-agents parse context from text | Typed `ResearchState` — costlier but deterministic |
| **No response caching** | Same "analyze TCS" query runs full pipeline every time | Redis cache: `(query_hash, company_id, age)` → TTL-based |
| **No streaming** | `agent.invoke()` blocks until complete | `agent.astream()` + FastAPI `StreamingResponse` (SSE) |
| **No page tracking for filings** | Company filing chunks lack page numbers | Preserve page boundaries during ETL chunking |

### 6.2 Production Roadmap (3 Months)

```
MONTH 1 — HARDENING
├── JWT authentication (register, login, middleware)
├── PostgresSaver for durable conversation state
├── Redis response cache (query_hash + TTL)
├── Rate limiting per user tier
└── CI/CD pipeline (GitHub Actions: lint, test, build)

MONTH 2 — OBSERVABILITY + STREAMING
├── OpenTelemetry tracing (Jaeger) + Grafana dashboards
├── Per-sub-agent latency metrics (p50/p95/p99)
├── LLM token usage + cost tracking
├── Streaming chat responses (SSE, token-by-token)
└── Alerting: agent failure rate > 5%, LLM latency > 15s

MONTH 3 — ML + CAUSAL ENHANCEMENTS
├── Fine-tune model on Indian financial data (annual reports, concall transcripts)
├── Add page tracking to company filings ETL (page boundaries in chunking)
├── Anomaly-based risk detection (sector-relative, not absolute thresholds)
├── Historical analog engine (vector similarity for news event clustering)
└── Multilingual sentiment (Hindi, Gujarati, Tamil business media)
```

### 6.3 Hallucination Mitigation

```
LAYER 1 — TOOLS: Every tool returns real data or explicit error. No guesses.
LAYER 2 — PROMPTS: Every sub-agent prompt forbids fabrication.
LAYER 3 — CITATIONS: doc-insight enforces page-level provenance.
LAYER 4 — TEMPERATURE: 0.3 for analytical work (default), could go to 0.0.
LAYER 5 — UX: Sources bar shows which tools were used. Inline citations show
          [Page N] references. Users can verify every claim.
LAYER 6 — PLANNED: Grounding validation — post-process response, extract all
          numbers, cross-reference against raw tool outputs, flag orphans.
```

---

## CHEAT SHEET — 25 Most Likely Interview Questions

1. **"What is EquityAI?"** → AI-native equity research platform for Indian stocks (NSE/BSE) using pure LangGraph multi-agent orchestration with 7 specialist sub-agents, Celery ETL for financial filings, FinBERT sentiment analysis, Qdrant vector search, and a fully implemented causal intelligence system (GDELT, commodity prices, event classification, portfolio impact analysis).

2. **"Why pure LangGraph? Why did you remove deepagents?"** → Groq model compatibility required custom ToolMessage sanitization that deepagents' opaque internals couldn't support. Routing transparency needed explicit conditional edges. Memory was simple enough for flat-file tools. Traded ~400 lines of graph plumbing for full control and debuggability.

3. **"Why MessagesState instead of a typed ResearchState?"** → Speed of implementation — MessagesState works with LangGraph's ToolNode and tools_condition out of the box. A typed state with 15+ fields requires TypedDict definitions, reducers, and wiring every node. MessagesState got us from zero to working multi-agent system in days. The tradeoff: sub-agents parse context from natural language task descriptions rather than structured state fields.

4. **"Walk me through a full query from user input to response."** → `POST /chat/query` → `ChatService.process_query()` enriches message → `build_research_agent()` returns singleton LangGraph graph → `agent.invoke({"messages": [...]})` → Orchestrator agent node interprets query per routing table in prompt → calls `task_subagent(name="...")` → `_route_after_agent` directs to sub_agent node → sub-agent runs its own 2-node ReAct loop → returns output → orchestrator synthesizes → ChatMessages persisted → response returned.

5. **"What are the 7 sub-agents?"** → Company deep-dive (financials, ratios, 8 risk flags, filings, news), comparison (JSON output for React table), portfolio (holdings, allocation, HHI, risk metrics), news-sentiment (headlines + FinBERT), doc-insight (uploaded docs with mandatory page citations), thematic-discovery (global vector search across all companies), and causal (hidden pattern detection: GDELT events → commodities → sectors → stocks).

6. **"What does the causal sub-agent do?"** → Detects hidden patterns by correlating across three data domains: commodity price changes (from `commodity_prices` refreshed every 15 min), geopolitical events (from GDELT, classified by `EventImpactClassifier`), and classified news (from RSS → FinBERT → `NewsClassifier`). Cross-references portfolio holdings against `SECTOR_COMMODITY_MAP` and `sector_exposures` to determine impact direction and confidence. Builds causal chains: trigger → commodity → sector → company.

7. **"How does the conditional routing work?"** → `_route_after_agent()` checks the last message: if it contains a `task_subagent` tool call → route to `sub_agent` node. If it contains any other tool call → route to `tools` node. Otherwise → END. The LLM decides which sub-agent to call based on the routing table in the orchestrator prompt. The conditional edge makes the routing deterministic and debuggable once the LLM has made its decision.

8. **"How does sub-agent delegation work?"** → `task_subagent(name, task)` looks up the compiled sub-agent graph from a lazy-loaded registry, invokes it with `{"messages": [HumanMessage(content=task)]}` plus `recursion_limit=50`, and returns the final message content. Each sub-agent is a 2-node ReAct graph (agent ⇄ tools) built by `_build_subagent_graph(spec)` and compiled once, cached forever.

9. **"How does the ToolMessage sanitization work and why is it needed?"** → Groq's `gpt-oss` models reject `ToolMessage` with `null`, empty string, or list content — they return HTTP 400. Both `_tools_node` (orchestrator) and `safe_tools_node` (sub-agents) wrap LangGraph's `ToolNode` with defensive padding: `null → "[no data]"`, `[] → "[no data]"`, `"" → "[no data]"`. Without this, certain tool outputs (empty vector search results, etc.) crash the agent run.

10. **"What is the memory system?"** → Flat-file tools: `memory_read(path)` reads from `workflow_runs/memories/`, `memory_write(path, content)` writes to it, `read_skill(name)` reads `SKILL.md` from `workflow_runs/skills/`. Skills are seeded at startup from `src/agents/skills/`. The `MemorySaver` checkpointer handles conversation continuity within a session. No deepagents CompositeBackend — replaced by 77 lines of file I/O.

11. **"How does the NLP sentiment pipeline work?"** → RSS feeds (Google News, Reuters, Yahoo Finance) fetched concurrently with `asyncio.Semaphore(3)`. Deduplicated by URL + headline SHA-256. FinBERT (`ProsusAI/finbert`) classifies positive/negative/neutral with confidence mapped to -1.0 to +1.0 score. `NewsClassifier` adds commodity/sector impact tags (supply/demand, direction, confidence ≥ 0.6). Results cached in `news_articles` and `classified_news` tables.

12. **"How does GDELT integration work?"** → `GDELTFreeClient` (free tier, no auth) queries `api.gdeltproject.org/api/v2/doc/doc` hourly with 3 queries: Middle East oil/conflict, Russia/Ukraine gas, commodity supply disruption. `EventImpactClassifier` keyword-matches events against 8 pattern groups (middle_east, russia_ukraine, us_china, india, brazil_weather, fed_rates, europe_energy, shipping). Pre-classified impact stored in `raw_data` JSON. Goldstein scale stored but not yet used in score computation.

13. **"How does portfolio causal analysis work?"** → `CausalService.analyze_portfolio()` iterates holdings → gets company sector → looks up `SECTOR_COMMODITY_MAP[sector]` → checks commodity price changes ≥ 3% → considers `SectorExposure.impact_direction` → computes confidence = `min(0.9, 0.5 + |change_pct|/100)` → generates insight dicts → `save_insights()` persists to `CausalInsight` table (24h expiry). Agent tool is cache-first (4h TTL), compute-fresh on miss.

14. **"What are the pre-seeded causal chains?"** → 12 chains in `causal_chains` table, each a 3-hop path: trigger → commodity → intermediate → sector. Examples: "Middle East Conflict → WTI → Jet Fuel → Aviation" (confidence 0.80), "Russia/Ukraine → Natural Gas → Fertilizer" (0.75), "Brazil Drought → Sugar → Indian Sugar companies" (0.70). Used as templates — at runtime, the service checks if trigger conditions are active and propagates impact.

15. **"How does page-level citation work for uploaded documents?"** → `DocumentProcessor._parse_pdf()` assigns `page_number` per page → `_chunk_pages()` inherits it → upserted into Qdrant `user_uploads` with `page_number` in payload → `VectorService.search_user_upload()` returns `page_number` with results → doc-insight prompt demands `[Page N]` citations 4 times → LLM writes them inline → ReactMarkdown renders them. Full provenance: PDF page → Qdrant → tool output → LLM → markdown.

16. **"Why store data in both Qdrant and PostgreSQL?"** → Different purposes. PostgreSQL: structured relational data (companies, portfolios, financials, users) with ACID transactions, JOINs, foreign keys. Qdrant: 768d vector embeddings for semantic search with HNSW indexing and payload filtering. Complementary via shared IDs — Qdrant finds relevant chunks; PostgreSQL provides structured context. Standard RAG architecture, not duplication.

17. **"What commodities are tracked and from what sources?"** → Energy: WTI, Brent, Natural Gas, Diesel, Gasoline, Coal (OilPriceAPI, every 15 min). Metals/Agriculture: Gold (XAU), Silver (XAG), Copper, Wheat, Sugar, Corn, Coffee, Cotton (CommodityPriceAPI). Additionally accessible: FRED API (oil, gold, silver, copper, natural gas). Stored in `commodity_prices` table with price, change, change_pct, source, timestamp.

18. **"What's the biggest risk in this architecture?"** → LLM non-determinism in financial context. Same query might route differently or produce slightly different numbers. Mitigated by: temperature=0.3, explicit tool outputs (no fabrication), the `_route_after_agent` deterministic conditional edge, source attribution on data points. For production: grounding validation (cross-check numbers against tool outputs) + human-in-the-loop for high-stakes queries.

19. **"How would you scale to 10,000 users?"** → Multi-tier Redis cache (query_hash × company_id × data_age) absorbs ~90% repeat queries. LLM provider rotation (Ollama local + Groq free tier + OpenAI paid) optimizes cost. Horizontal scaling of stateless FastAPI workers behind load balancer. Celery worker auto-scaling by queue depth. PostgreSQL read replicas. Qdrant clustering. Per-tier agent instances with configurable model quality.

20. **"What's missing for production?"** → JWT authentication (currently UUID in localStorage), PostgresSaver (currently MemorySaver lost on restart), Redis response caching, rate limiting, OpenTelemetry tracing (currently file-based logging only), streaming responses (currently blocking `invoke()`), CI/CD pipeline, and page tracking for company filings ETL.

21. **"How would you improve the causal system?"** → Streaming recalibration: compare predicted vs actual margin impacts each quarter, nudge elasticity coefficients. Vector similarity for news event clustering: find top-5 most similar historical events to predict stock reactions. Causal discovery algorithms (PC algorithm, NOTEARS): discover relationships from data, not manual curation. Multilingual sentiment for Indian regional media. Goldstein scale integration into quantitative scoring.

22. **"How does the orchestrator decide between multiple sub-agents for complex queries?"** → The system prompt routing table maps intents to sub-agents. For complex queries, the prompt says: "For 'where to invest' in the context of their current portfolio, you may invoke both portfolio (for rebalancing) and thematic-discovery (for new ideas)." The LLM calls `task_subagent` sequentially — first portfolio, then thematic-discovery — and synthesizes both outputs.

23. **"What observability exists?"** → `WorkflowRunLogger` writes structured JSON logs to `workflow_runs/YYYY-MM-DD/HH-MM-SS_slug/`: `user_input.json`, `agent_calls.log` (per-agent events with timestamps + errors), `tool_calls.log` (per-tool I/O + durations), `final_output.json`. ETL runs tracked in `etl_runs` table with status, records, duration. Planned: OpenTelemetry distributed tracing (every agent call, tool invocation, LLM request) + Grafana dashboards.

24. **"How does the ETL pipeline work from crawl to agent-queryable data?"** → Crawl: NSE/BSE API + IR page probing → download filings (PDF/PPT/XLSX) → SHA-256 dedup. Transform: pdfplumber extraction → semantic chunking by financial section headers (512 tokens, 50 overlap) → nomic-embed-text embeddings (768d) → LLM enrichment (timeline summary, red flags, metrics at temperature=0). Load: upsert into Qdrant `company_filings` with payload metadata. Total: Celery task `process_filing` chains all steps.

25. **"What would you build next with 3 more months?"** → Month 1: JWT auth, PostgresSaver, Redis caching, rate limiting, CI/CD. Month 2: OpenTelemetry + Grafana, streaming responses, page tracking for company filings ETL, anomaly-based risk detection (sector-relative thresholds). Month 3: fine-tune model on Indian financial data, historical analog engine (vector similarity for event clustering), multilingual sentiment, causal discovery algorithms for graph edge auto-discovery.
