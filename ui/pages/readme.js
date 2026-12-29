'use strict';

// Build documentation using text nodes only. Embedded HTML is displayed as text.
function markdown(parent,text,source) {
  const lines=text.replace(/\r\n?/g,'\n').split('\n');
  function inline(node,line) {
    const pattern=/(!?\[([^\]]+)\]\(([^)\s]+)(?:\s+"[^"]*")?\)|\x60([^\x60]+)\x60|\*\*([^*]+)\*\*|\*([^*]+)\*)/g;
    let cursor=0;
    for (const match of line.matchAll(pattern)) {
      node.append(line.slice(cursor,match.index));
      if (match[2]) {
        let url;
        try {url=new URL(match[3],source.startsWith('https://')?source:undefined);} catch {}
        if (url?.protocol==='https:' && !url.username && !url.password) {
          const a=document.createElement('a');
          a.textContent=match[2];
          a.href=url.href;
          a.target='_blank';
          a.rel='noopener noreferrer';
          node.append(a);
        } else node.append(match[2]);
      } else {
        const item=document.createElement(match[4]?'code':match[5]?'strong':'em');
        item.textContent=match[4]||match[5]||match[6];
        node.append(item);
      }
      cursor=match.index+match[0].length;
    }
    node.append(line.slice(cursor));
  }

  let list=null, paragraph=null, code=null, table=null;
  for(let index=0;index<lines.length;index++) {
    const line=lines[index];
    if (/^\s*(?:\x60{3,}|~{3,})/.test(line)) {
      list=paragraph=table=null;
      if (code) {code=null;continue;}
      code=document.createElement('pre');
      parent.append(code);
      continue;
    }
    if (code) {code.append(line+'\n');continue;}
    if (!line.trim()) {list=paragraph=table=null;continue;}
    const heading=/^(#{1,6})\s+(.+)$/.exec(line);
    if (heading) {
      list=paragraph=table=null;
      const node=document.createElement('h'+Math.min(heading[1].length+1,6));
      inline(node,heading[2]);
      parent.append(node);
      continue;
    }
    if (/^\s*(?:-{3,}|\*{3,}|_{3,})\s*$/.test(line)) {
      parent.append(document.createElement('hr'));
      list=paragraph=table=null;continue;
    }
    const cells=line.trim().replace(/^\||\|$/g,'').split('|').map(cell=>cell.trim());
    if (line.includes('|') && /^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(lines[index+1]||'')) {
      list=paragraph=null;
      table=document.createElement('table');
      const row=table.insertRow();
      for (const cell of cells) {const th=document.createElement('th');inline(th,cell);row.append(th);}
      parent.append(table);
      index++;continue;
    }
    if (table && line.includes('|')) {
      const row=table.insertRow();
      for (const cell of cells) inline(row.insertCell(),cell);
      continue;
    }
    table=null;
    const bullet=/^\s*([-+*]|\d+[.)])\s+(.+)$/.exec(line);
    if (bullet) {
      paragraph=null;
      const tag=/^\d/.test(bullet[1])?'OL':'UL';
      if (list?.tagName!==tag) {list=document.createElement(tag);parent.append(list);}
      const li=document.createElement('li');inline(li,bullet[2]);list.append(li);
      continue;
    }
    list=null;
    if (/^>\s?/.test(line)) {
      const quote=document.createElement('blockquote');inline(quote,line.replace(/^>\s?/,''));parent.append(quote);
      paragraph=null;continue;
    }
    if (!paragraph) {paragraph=document.createElement('p');parent.append(paragraph);}
    else paragraph.append('\n');
    inline(paragraph,line);
  }
}
