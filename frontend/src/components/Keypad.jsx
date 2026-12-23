import React from 'react'

export default function Keypad({
  onRuns,
  onExtras,
  onWicket,
  onUndo,
}) {
  return (
    <div className="keypad">
      <button className="btn run" onClick={() => onRuns(1)}>1</button>
      <button className="btn run" onClick={() => onRuns(2)}>2</button>
      <button className="btn run" onClick={() => onRuns(3)}>3</button>
      <button className="btn run" onClick={() => onRuns(4)}>4</button>

      <button className="btn run" onClick={() => onRuns(5)}>5</button>
      <button className="btn run" onClick={() => onRuns(6)}>6</button>
      <button className="btn extra" onClick={() => onExtras('nb')}>NB</button>
      <button className="btn extra" onClick={() => onExtras('wd')}>WD</button>

      <button className="btn extra" onClick={() => onExtras('bye')}>Bye</button>
      <button className="btn extra" onClick={() => onExtras('lb')}>LB</button>
      <button className="btn wicket span-2" onClick={() => onWicket()}>Wicket</button>

      <button className="btn ctl" onClick={() => onUndo()}>Undo</button>
      <button className="btn ctl">Over Done</button>
      <button className="btn ctl" onClick={() => {}}>Striker</button>
      <button className="btn ctl">Bowler</button>
    </div>
  )
}
