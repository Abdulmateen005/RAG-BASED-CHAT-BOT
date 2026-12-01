(() => {
  const button = document.getElementById("record");
  const status = document.getElementById("status");
  const SpeechRecognition =
    window.SpeechRecognition || window.webkitSpeechRecognition;

  const sendMessage = (type, payload) => {
    window.parent.postMessage(
      { isStreamlitMessage: true, type, ...payload },
      "*",
    );
  };

  const setHeight = () => {
    sendMessage("streamlit:setFrameHeight", {
      height: document.body.scrollHeight,
    });
  };

  if (!SpeechRecognition) {
    button.disabled = true;
    status.textContent =
      "Voice input is unavailable in this browser. Use Chrome or type your question.";
  } else {
    button.addEventListener("click", () => {
      const recognition = new SpeechRecognition();
      recognition.lang = "en-US";
      recognition.interimResults = false;
      recognition.maxAlternatives = 1;

      button.disabled = true;
      status.textContent = "Listening...";

      recognition.addEventListener("result", (event) => {
        const transcript = event.results[0][0].transcript.trim();
        if (transcript) {
          sendMessage("streamlit:setComponentValue", {
            value: transcript,
            dataType: "json",
          });
          status.textContent = "Transcript captured.";
        } else {
          status.textContent = "No speech was detected. Try again or type your question.";
        }
      });

      recognition.addEventListener("error", (event) => {
        const messages = {
          "not-allowed": "Microphone access was denied. Allow access or type your question.",
          "no-speech": "No speech was detected. Try again or type your question.",
          network: "Speech recognition is unavailable. Try again or type your question.",
        };
        status.textContent =
          messages[event.error] ||
          "Speech recognition failed. Try again or type your question.";
      });

      recognition.addEventListener("end", () => {
        button.disabled = false;
        setHeight();
      });

      try {
        recognition.start();
      } catch {
        button.disabled = false;
        status.textContent =
          "Could not start speech recognition. Try again or type your question.";
      }
    });
  }

  window.setTimeout(() => {
    sendMessage("streamlit:componentReady", { apiVersion: 1 });
    window.setTimeout(setHeight, 100);
  }, 100);
})();
