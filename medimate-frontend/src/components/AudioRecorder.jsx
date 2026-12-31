import { useEffect, useRef, useState } from 'react';
import { Mic, Square } from 'lucide-react';
import { Message } from './UI.jsx';

const idle = Array.from({ length: 74 }, (_, i) =>
  6 + Math.abs(Math.cos(i * 2.6) * Math.sin(i / 4.5) * Math.sin(Math.PI * i / 73)) * 46);

export default function AudioRecorder({ recording, setRecording, onComplete }) {
  const [error, setError] = useState('');
  const [seconds, setSeconds] = useState(0);
  const [levels, setLevels] = useState([]);
  const device = useRef({});
  const mounted = useRef(true);

  function cleanup() {
    const { stream, timer, context } = device.current;
    clearInterval(timer);
    stream?.getTracks().forEach(t => t.stop());
    context?.close().catch(() => {});
    device.current = {};
  }

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; cleanup(); };
  }, []);

  async function start() {
    setError('');
    setRecording(true);
    setSeconds(0);
    setLevels([]);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (!mounted.current) return stream.getTracks().forEach(t => t.stop());
      device.current.stream = stream;
      const recorder = new MediaRecorder(stream);
      const chunks = [];
      const context = new AudioContext();
      device.current.context = context;
      const analyser = context.createAnalyser();
      analyser.fftSize = 512;
      context.createMediaStreamSource(stream).connect(analyser);
      const samples = new Uint8Array(analyser.fftSize);
      recorder.ondataavailable = e => { if (e.data.size) chunks.push(e.data); };
      recorder.onstop = () => {
        if (!mounted.current) return;
        cleanup();
        setRecording(false);
        const type = recorder.mimeType;
        const ext = type.includes('mp4') ? 'mp4' : type.includes('ogg') ? 'ogg' : 'webm';
        onComplete(new File(chunks, 'recording.' + ext, { type }));
      };
      recorder.start(500);
      device.current.recorder = recorder;
      const startTime = Date.now();
      device.current.timer = setInterval(() => {
        analyser.getByteTimeDomainData(samples);
        const peak = samples.reduce((v, n) => Math.max(v, Math.abs(n - 128)), 0);
        setLevels(values => [...values.slice(-73), Math.min(58, 5 + peak * 1.3)]);
        const elapsed = Math.floor((Date.now() - startTime) / 1000);
        setSeconds(elapsed);
        if (elapsed >= 899 && recorder.state === 'recording') recorder.stop();
      }, 100);
    } catch {
      cleanup();
      setRecording(false);
      setError('Microphone unavailable. Allow microphone access, upload audio, or enter a transcript.');
    }
  }

  const pending = recording && !levels.length;
  const time = [Math.floor(seconds / 60), seconds % 60].map(v => String(v).padStart(2, '0')).join(':');
  return <div className={'recorder' + (recording ? ' live' : '')}>
    <div className="wave" aria-hidden="true">{idle.map((height, i) =>
      <i key={i} style={{ height: recording ? levels[i - 74 + levels.length] || 5 : height }} />)}</div>
    <strong>{pending ? 'Waiting for microphone…' : recording ? 'Recording · ' + time : 'Ready to record'}</strong>
    <button className="primary" disabled={pending} onClick={() => recording ? device.current.recorder?.stop() : start()}>
      {recording ? <><Square size={15} fill="currentColor" />Stop recording</> : <><Mic size={18} />Start recording</>}
    </button>
    <Message danger>{error}</Message>
  </div>;
}
