import ChatUI from "./components/ChatUI";
import KnowledgeSources from "./components/KnowledgeSources";
import "./index.css";

function App() {
  return (
    <div className="app-container">
      <div className="sidebar">
        <KnowledgeSources />
      </div>
      <div className="chat-section">
        <ChatUI />
      </div>
    </div>
  );
}

export default App;