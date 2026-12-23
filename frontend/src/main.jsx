import React, { useState, useEffect, useRef } from 'react';
import ReactDOM from 'react-dom/client';
import './style.css';

function App() {
  const [login, setLogin] = useState('');
  const [name, setName] = useState('');
  const [text, setText] = useState('');
  const [messages, setMessages] = useState([]);
  const socket = useRef(null);
  const list = useRef(null);

  useEffect(() => {
    if (!name) return;
    socket.current = new WebSocket('ws://127.0.0.1:8000/ws/' + name);
    socket.current.onmessage = (event) => {
      const data = JSON.parse(event.data);
      setMessages((old) => [...old, data]);
    };
    return () => socket.current.close();
  }, [name]);

  useEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [messages]);

  function leave() {
    setName('');
    setMessages([]);
  }

  function enter(e) {
    e.preventDefault();
    if (login.trim() === '') return;
    setName(login.trim());
  }

  function sendMessage(e) {
    e.preventDefault();
    if (text.trim() === '') return;
    if (socket.current.readyState !== WebSocket.OPEN) return;
    socket.current.send(JSON.stringify({ text: text }));
    setText('');
  }

  if (name === '') {
    return (
      <form className="login" onSubmit={enter}>
        <h1>Чат</h1>
        <p>Введите свое имя:</p>
        <input autoFocus value={login} onChange={(e) => setLogin(e.target.value)} />
        <button>Войти</button>
      </form>
    );
  }

  return (
    <div className="chat">
      <div className="top">
        <h2>Вы вошли как {name}</h2>
        <button onClick={leave}>Выйти</button>
      </div>

      <div className="messages" ref={list}>
        {messages.map((item, index) => {
          if (item.type === 'system') {
            return <p key={index} className="system">{item.text}</p>;
          }
          return (
            <p key={index} className={item.username === name ? 'my' : ''}>
              <span className="time">[{item.timestamp}]</span> <b>{item.username}:</b> {item.text}
            </p>
          );
        })}
      </div>

      <form className="send" onSubmit={sendMessage}>
        <input autoFocus value={text} onChange={(e) => setText(e.target.value)} placeholder="Сообщение" />
        <button>Отправить</button>
      </form>
    </div>
  );
}

ReactDOM.createRoot(document.getElementById('root')).render(<App />);
