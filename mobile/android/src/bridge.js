// Injected only into the packaged document. The Android host gives this
// top-level origin a single message channel. There is no JS reflection API.
(() => {
  let channel, voices = [], active, id = 0;
  const changes = new EventTarget();
  const post = payload => {
    if (channel) channel.postMessage(JSON.stringify(payload));
    else throw new Error('Native reader is still starting');
  };
  window.addEventListener('message', event => {
    if (channel || event.data !== 'aan-local' || event.ports.length !== 1) return;
    channel = event.ports[0];
    channel.onmessage = ({data}) => {
      if (data.startsWith('[')) {
        voices = JSON.parse(data).filter(v => v.localService === true)
          .sort((a,b) => b.quality - a.quality || a.name.localeCompare(b.name));
        changes.dispatchEvent(new Event('voiceschanged'));
        return;
      }
      if (!active) return;
      const [kind, token] = data.split(':');
      if (Number(token) !== id) return;
      const current = active;
      active = null;
      if (kind === 'end') current.onend?.();
      else current.onerror?.({error:'voice-unavailable'});
    };
  });
  window.AanUtterance = class {
    constructor(text) { this.text = text; this.rate = 1; }
  };
  window.AanSpeech = {
    addEventListener: changes.addEventListener.bind(changes),
    getVoices: () => voices.slice(),
    cancel() {
      active = null;
      if (channel) post({action:'stop'});
    },
    speak(utterance) {
      active = utterance;
      post({action:'speak', id:++id, voice:utterance.voice.name, rate:utterance.rate, text:utterance.text});
    }
  };
  window.aanSave = (name, text) => post({action:'save', name, text});
  window.aanPrint = () => post({action:'print'});
})();
