const { useState, useEffect, useRef } = React;

function App() {
  const [activeAgent, setActiveAgent] = useState(0);
  const [payload, setPayload] = useState(null);
  const [logs, setLogs] = useState([]);
  const [prompt, setPrompt] = useState("");
  const [isProcessing, setIsProcessing] = useState(false);
  const logEndRef = useRef(null);

  useEffect(() => {
    // Determine WebSocket URL dynamically based on current host
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws`;
    const ws = new WebSocket(wsUrl);
    
    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      if (data.active_agent !== undefined) {
        setActiveAgent(data.active_agent);
      }
      if (data.payload) {
        setPayload(data.payload);
      }
      if (data.log) {
        setLogs(prev => [...prev, data.log]);
      }
      if (data.active_agent === 0 && data.payload?.final_output) {
        setIsProcessing(false);
      }
    };

    return () => ws.close();
  }, []);

  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [logs]);

  const handleStart = async (e) => {
    e.preventDefault();
    if (!prompt.trim()) return;
    setIsProcessing(true);
    setLogs(["Starting AI Office Pipeline..."]);
    
    try {
      await fetch('/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt })
      });
    } catch (error) {
      console.error(error);
      setIsProcessing(false);
    }
  };

  const agents = [
    { id: 1, name: "Scribe", role: "Scriptwriter", top: '25%', left: '20%' },
    { id: 2, name: "Lumina", role: "Visual Designer", top: '25%', left: '70%' },
    { id: 3, name: "Echo", role: "Audio Specialist", top: '50%', left: '25%' },
    { id: 4, name: "Prism", role: "Refinement", top: '50%', left: '65%' },
    { id: 5, name: "Aegis", role: "Supervisor", top: '75%', left: '35%' },
    { id: 6, name: "Nexus", role: "Overseer", top: '75%', left: '55%' },
  ];

  return (
    <div className="app-container">
      <div className="office-view">
        <div className="background-image">
          {agents.map(agent => (
            <div 
              key={agent.id}
              className={`workstation ${activeAgent === agent.id ? 'active' : (activeAgent !== 0 ? 'dimmed' : '')}`}
              style={{ top: agent.top, left: agent.left }}
            >
              <div className="agent-marker"></div>
              <div className="agent-label">
                <strong>{agent.name}</strong>
                <span>{agent.role}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
      
      <div className="sidebar">
        <div className="input-section">
          <h2>Virtual AI Office</h2>
          <form onSubmit={handleStart}>
            <textarea 
              value={prompt}
              onChange={e => setPrompt(e.target.value)}
              placeholder="Enter task for the office..."
              disabled={isProcessing}
            />
            <button type="submit" disabled={isProcessing || !prompt.trim()}>
              {isProcessing ? 'Processing...' : 'Deploy Task'}
            </button>
          </form>
        </div>

        <div className="terminal">
          <div className="terminal-header">Office Logs</div>
          <div className="terminal-logs">
            {logs.map((log, i) => (
              <div key={i} className="log-entry">{'>'} {log}</div>
            ))}
            <div ref={logEndRef} />
          </div>
        </div>

        <div className="payload-viewer">
          <div className="terminal-header">Master JSON Payload</div>
          <pre>
            {payload ? JSON.stringify(payload, null, 2) : "// Awaiting data..."}
          </pre>
        </div>
      </div>
    </div>
  );
}

const root = ReactDOM.createRoot(document.getElementById('root'));
root.render(<App />);
