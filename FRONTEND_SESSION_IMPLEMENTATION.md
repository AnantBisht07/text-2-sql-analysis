# Frontend Session Management - User Never Sees session_id

## The Key Concept

**The user NEVER manages session_id manually!** The frontend code handles it automatically behind the scenes.

---

## React Implementation (Simple & Clean)

```javascript
import { useState } from 'react';

function ChatInterface() {
  const [messages, setMessages] = useState([]);
  const [sessionId, setSessionId] = useState(null);  // Stored in state
  const [inputMessage, setInputMessage] = useState('');

  const sendMessage = async () => {
    if (!inputMessage.trim()) return;

    // Add user message to UI
    setMessages(prev => [...prev, { role: 'user', content: inputMessage }]);
    const message = inputMessage;
    setInputMessage('');

    try {
      // Send to API - session_id automatically included
      const response = await fetch('http://localhost:8001/api/v1/chat', {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${accessToken}`,
          'X-Project-ID': projectId,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          message: message,
          session_id: sessionId  // null on first message, then auto-filled
        })
      });

      const data = await response.json();

      // Save session_id from first response (one time only)
      if (!sessionId && data.session_id) {
        setSessionId(data.session_id);
      }

      // Add agent response to UI
      setMessages(prev => [...prev, { role: 'agent', content: data.response }]);

    } catch (error) {
      console.error('Error:', error);
    }
  };

  return (
    <div className="chat-container">
      <div className="messages">
        {messages.map((msg, idx) => (
          <div key={idx} className={`message ${msg.role}`}>
            {msg.content}
          </div>
        ))}
      </div>

      <div className="input-area">
        <input
          value={inputMessage}
          onChange={(e) => setInputMessage(e.target.value)}
          onKeyPress={(e) => e.key === 'Enter' && sendMessage()}
          placeholder="Ask anything..."
        />
        <button onClick={sendMessage}>Send</button>
      </div>
    </div>
  );
}
```

**How it works:**
1. User types "fetch my emails" → Frontend sends with `session_id: null`
2. Backend returns `{ "session_id": "abc-123", ... }`
3. Frontend saves: `setSessionId("abc-123")`
4. User types "show more" → Frontend sends with `session_id: "abc-123"` (automatic!)
5. Agent remembers context ✅

---

## Vue.js Implementation

```javascript
<template>
  <div class="chat">
    <div v-for="msg in messages" :key="msg.id">
      {{ msg.content }}
    </div>
    <input v-model="input" @keyup.enter="send" />
    <button @click="send">Send</button>
  </div>
</template>

<script>
export default {
  data() {
    return {
      sessionId: null,  // Stored in component state
      messages: [],
      input: ''
    };
  },
  methods: {
    async send() {
      if (!this.input.trim()) return;

      // Add user message
      this.messages.push({ role: 'user', content: this.input });
      const message = this.input;
      this.input = '';

      try {
        const response = await fetch('http://localhost:8001/api/v1/chat', {
          method: 'POST',
          headers: {
            'Authorization': `Bearer ${this.$auth.token}`,
            'X-Project-ID': this.$auth.projectId,
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            message: message,
            session_id: this.sessionId  // Automatically included
          })
        });

        const data = await response.json();

        // Save session_id from first response
        if (!this.sessionId && data.session_id) {
          this.sessionId = data.session_id;
        }

        // Add agent response
        this.messages.push({ role: 'agent', content: data.response });

      } catch (error) {
        console.error('Error:', error);
      }
    }
  }
};
</script>
```

---

## Angular Implementation

```typescript
// chat.service.ts
import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';

@Injectable({ providedIn: 'root' })
export class ChatService {
  private sessionId: string | null = null;  // Stored in service

  constructor(private http: HttpClient) {}

  sendMessage(message: string) {
    return this.http.post('/api/v1/chat', {
      message: message,
      session_id: this.sessionId  // Automatically included
    }).pipe(
      tap((response: any) => {
        // Save session_id from first response
        if (!this.sessionId && response.session_id) {
          this.sessionId = response.session_id;
        }
      })
    );
  }
}
```

---

## Vanilla JavaScript (No Framework)

```javascript
class ChatManager {
  constructor() {
    this.sessionId = null;  // Stored in class
    this.apiUrl = 'http://localhost:8001/api/v1/chat';
  }

  async sendMessage(message) {
    try {
      const response = await fetch(this.apiUrl, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${accessToken}`,
          'X-Project-ID': projectId,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          message: message,
          session_id: this.sessionId  // Automatically included
        })
      });

      const data = await response.json();

      // Save session_id from first response
      if (!this.sessionId && data.session_id) {
        this.sessionId = data.session_id;
        console.log('Session started:', this.sessionId);
      }

      return data;

    } catch (error) {
      console.error('Error:', error);
    }
  }
}

// Usage
const chat = new ChatManager();
document.getElementById('send-btn').onclick = () => {
  const input = document.getElementById('message-input');
  chat.sendMessage(input.value);
  input.value = '';
};
```

---

## Persist Session Across Page Refreshes

```javascript
// Store session_id in localStorage
const [sessionId, setSessionId] = useState(() => {
  return localStorage.getItem('chat_session_id') || null;
});

// When session_id is received from API:
if (data.session_id) {
  setSessionId(data.session_id);
  localStorage.setItem('chat_session_id', data.session_id);  // Persist it
}

// "New Conversation" button:
const startNewConversation = () => {
  localStorage.removeItem('chat_session_id');  // Clear it
  setSessionId(null);
  setMessages([]);
};
```

---

## User Experience

From the user's perspective:

1. **User opens chat**
2. **User types**: "fetch my emails"
   - Frontend: Sends `{ message: "...", session_id: null }`
   - Backend: Returns `{ session_id: "abc-123", ... }`
   - Frontend: Saves session_id in state
3. **User types**: "show more"
   - Frontend: Sends `{ message: "...", session_id: "abc-123" }` (automatic!)
   - Backend: Loads previous conversation from database
   - Agent remembers context ✅
4. **User types**: "give me a summary"
   - Frontend: Sends `{ message: "...", session_id: "abc-123" }` (automatic!)
   - Agent remembers entire conversation ✅

**The user never sees or manages the session_id - it's all automatic!**

---

## New Conversation Feature

```javascript
<button onClick={() => {
  setSessionId(null);  // Clear session
  setMessages([]);      // Clear messages
  localStorage.removeItem('chat_session_id');  // Clear storage
}}>
  + New Conversation
</button>
```

---

## Summary

**Frontend Flow:**
1. Store `session_id` in component state (React useState, Vue data, Angular service)
2. On first API call, set `session_id: null` in request body
3. Save the `session_id` from response
4. On all subsequent calls, automatically include the saved `session_id`
5. Optional: Store in localStorage to persist across page refreshes

**User Experience:**
- User just types messages in chat
- Frontend handles session management automatically
- Agent remembers entire conversation
- "New Conversation" button starts fresh

**No manual session_id management needed by the user!**
