# Microphone component

`index.html` and `mic.js` provide a small Streamlit component using the browser's
Web Speech API. It supports English speech recognition in browsers that implement
`SpeechRecognition` (such as Chrome). The transcript is returned to the Streamlit
app and placed in the question field for review before submission. Typed questions
remain available in unsupported browsers.

Microphone access requires the user to grant browser permission. `localhost` is a
secure context; remote deployments must use HTTPS.

