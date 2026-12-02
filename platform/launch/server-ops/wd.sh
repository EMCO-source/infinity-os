# scwd watchdog: (1) re-push scrcpy jar, (2) start server if missing, (3) detect a wedged server (alive but silent) and kill it so (2) restarts it
cat > /tmp/probe.js <<'JSEOF'
// scrcpy health probe: request a real-size stream and require actual video bytes. exit 0 healthy / 1 wedged
const WebSocket=require('/ws-scrcpy/node_modules/ws');
const w=new WebSocket('ws://127.0.0.1:'+(process.argv[2]||'8001')+'/');
w.binaryType='nodebuffer';
let bytes=0,done=false;
function fin(c,s){if(done)return;done=true;console.log(s);process.exit(c)}
w.on('message',d=>{bytes+=d.length;if(bytes>3000)fin(0,'OK video bytes='+bytes)});
w.on('open',()=>setTimeout(()=>{
  const sb=Buffer.alloc(1+4+4+1+2*6+1+1+4+4+4);let o=0;
  o=sb.writeUInt8(101,o);o=sb.writeInt32BE(300000,o);o=sb.writeInt32BE(5,o);o=sb.writeInt8(5,o);
  o=sb.writeInt16BE(256,o);o=sb.writeInt16BE(480,o);for(let i=0;i<4;i++)o=sb.writeInt16BE(0,o);
  o=sb.writeInt8(1,o);o=sb.writeInt8(-1,o);o=sb.writeInt32BE(0,o);o=sb.writeInt32BE(0,o);sb.writeInt32BE(0,o);w.send(sb)},500));
w.on('error',e=>fin(1,'ERR '+e.message));
setTimeout(()=>fin(1,'WEDGED video_bytes='+bytes),8000);
JSEOF
FAILS=0; TICK=0
while true; do
  if ! adb shell "test -s /data/local/tmp/scrcpy-server.jar" 2>/dev/null; then
    adb push /ws-scrcpy/vendor/Genymobile/scrcpy/scrcpy-server.jar /data/local/tmp/scrcpy-server.jar >/dev/null 2>&1
  fi
  N=$(adb shell "ps -A -o ARGS | grep 'scrcpy.Serve[r]' | wc -l" 2>/dev/null | tr -d '\r ')
  if [ "${N:-0}" = "0" ]; then
    adb shell "CLASSPATH=/data/local/tmp/scrcpy-server.jar nohup app_process / com.genymobile.scrcpy.Server 1.19-ws2 web ERROR 8886 true >/dev/null 2>&1 &" 2>/dev/null
    FAILS=0; sleep 6
  else
    TICK=$((TICK+1))
    CU=$(adb shell "ps -A -o ARGS | grep 'scrcpy.CleanU[p]' | wc -l" 2>/dev/null | tr -d '\r ')
    if [ "${CU:-0}" -gt 4 ]; then adb shell "pkill -f com.genymobile.scrcpy.CleanUp" 2>/dev/null; fi
    if [ $((TICK % 9)) -ne 0 ]; then :
    elif timeout 14 node /tmp/probe.js 8001 >/tmp/probe.out 2>&1; then FAILS=0
    else
      FAILS=$((FAILS+1)); echo "$(date +%T) scrcpy probe failed ($FAILS/3): $(cat /tmp/probe.out)"
      if [ "$FAILS" -ge 3 ]; then
        echo "$(date +%T) scrcpy wedged: killing server + orphaned CleanUp processes"
        adb shell "pkill -f com.genymobile.scrcpy" 2>/dev/null
        FAILS=0; sleep 3
      fi
    fi
  fi
  sleep 10
done
