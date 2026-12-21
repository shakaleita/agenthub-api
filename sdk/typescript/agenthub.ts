export type Action = "read" | "draft" | "write" | "publish" | "delete" | "transfer";
export type Scenario = {tool: string; action: Action; policy?: "allow" | "review" | "deny";
  external?: boolean; sensitive?: boolean};
export type ModelRun = {agent: string; run_id: string; candidates: string[]; prompt: string};
export class AgentHub {
  constructor(private base = "http://127.0.0.1:8000", private apiToken = "") {}
  private async call(path: string, body?: unknown, agentToken?: string): Promise<unknown> {
    const response = await fetch(this.base.replace(/\/$/, "") + "/api/control/" + path, {
      method: body === undefined ? "GET" : "POST",
      headers: {"Content-Type": "application/json", "X-API-Token": this.apiToken,
        ...(agentToken ? {"X-Agent-Token": agentToken} : {})},
      body: body === undefined ? undefined : JSON.stringify(body),
      redirect: "error", signal: AbortSignal.timeout(30000)
    });
    if (!response.ok) throw new Error("AgentHub HTTP " + response.status);
    return response.json();
  }
  simulate(scenario: Scenario) { return this.call("simulate", scenario); }
  benchmark() { return this.call("benchmark"); }
  run(request: ModelRun, agentToken: string) { return this.call("models/run", request, agentToken); }
}
