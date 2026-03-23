document.addEventListener("DOMContentLoaded", function () {
    const chatBox = document.getElementById('chat-box');
    const userInput = document.getElementById('user-input');
    const sendBtn = document.getElementById('send-btn');

    sendBtn.addEventListener('click', sendMessage);

    userInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') sendMessage();
    });

    function sendMessage() {
        const text = userInput.value.trim();
        if (!text) return;

        addMessage(text, 'user');
        userInput.value = '';

        const typingIndicator = showTypingIndicator();

        // ✅ Python සර්වර් එකට සම්බන්ධ වන නිවැරදි URL එක (Port 5001)
        fetch('http://127.0.0.1:5001/api/automate', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ message: text })
        })
        .then(response => {
            if (!response.ok) {
                throw new Error(`Server Error: ${response.status}`);
            }
            return response.json();
        })
        .then(data => {
            typingIndicator.remove();
            if (data.reply) {
                addMessage(data.reply, 'bot');
            } else {
                addMessage("Server එකෙන් හිස් උත්තරයක් ආවා.", 'bot');
            }
        })
        .catch(error => {
            typingIndicator.remove();
            console.error('Error:', error);
            addMessage(`❌ Connection Failed! \n හේතුව: ${error.message}`, 'bot');
        });
    }

    function addMessage(text, sender) {
        const div = document.createElement('div');
        div.classList.add('message', sender === 'user' ? 'user-message' : 'bot-message');
        const content = document.createElement('div');
        content.classList.add('message-content');
        content.innerText = text;
        div.appendChild(content);
        chatBox.appendChild(div);
        chatBox.scrollTop = chatBox.scrollHeight;
    }

    function showTypingIndicator() {
        const div = document.createElement('div');
        div.classList.add('message', 'bot-message');
        div.innerHTML = `<div class="message-content">Thinking...</div>`;
        chatBox.appendChild(div);
        chatBox.scrollTop = chatBox.scrollHeight;
        return div;
    }
});