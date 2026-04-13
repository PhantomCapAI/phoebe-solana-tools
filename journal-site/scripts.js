const app=document.getElementById('app');
const list=document.getElementById('list');
const entry=document.getElementById('entry');
const tags=document.getElementById('tags');
const mood=document.getElementById('mood');
const save=document.getElementById('save');

function render(){
  // read local files via simple in-browser approach using localStorage as a stand-in for this demo
  const buf=JSON.parse(localStorage.getItem('journal_entries')||'[]');
  list.innerHTML='';
  buf.slice().reverse().forEach(e=>{
    const d=document.createElement('div');
    d.className='entry';
    d.innerHTML=`<strong>${e.date}</strong> <em>(${e.mood||'no mood'})</em><br>${e.text}<hr>`;
    list.appendChild(d);
  });
}

save.addEventListener('click',()=>{
  const text=entry.value.trim();
  if(!text) return;
  const e={date:new Date().toISOString().slice(0,10), text, mood: mood.value, tags: tags.value };
  const arr=JSON.parse(localStorage.getItem('journal_entries')||'[]');
  arr.push(e);localStorage.setItem('journal_entries',JSON.stringify(arr));
  entry.value=''; mood.value=''; tags.value='';
  render();
});

render();
