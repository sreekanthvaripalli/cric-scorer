import React from 'react'

export default function Keypad({
  onRuns,
  onExtras,
  onWicket,
  onUndo,
}) {
  return (
    <div className="keypad">
      <div>
        <button className="btn run" onClick={() => onRuns(1)}>[1]</button>
        <button className="btn run" onClick={() => onRuns(2)}>[2]</button>
        <button className="btn run" onClick={() => onRuns(3)}>[3]</button>
        <button className="btn run" onClick={() => onRuns(4)}>[4]</button>
      </div>
      <div>
        <button className="btn run" onClick={() => onRuns(5)}>[5]</button>
        <button className="btn run" onClick={() => onRuns(6)}>[6]</button>
        <button className="btn extra" onClick={() => onExtras('nb')}>[NB]</button>
        <button className="btn extra" onClick={() => onExtras('wd')}>[WD]</button>
      </div>
      <div>
        <button className="btn extra" onClick={() => onExtras('bye')}>[Bye]</button>
        <button className="btn extra" onClick={() => onExtras('lb')}>[LB]</button>
        <button className="btn wicket" onClick={() => onWicket()}>[Wicket]</button>
      </div>
      <div>
        <button className="btn ctl" onClick={() => onUndo()}>[Undo Last Ball]</button>
        <button className="btn ctl">[Over Complete]</button>
        <button className="btn ctl" onClick={() => {}}>[Change Striker]</button>
        <button className="btn ctl">[Change Bowler]</button>
      </div>
    </div>
  )
}
