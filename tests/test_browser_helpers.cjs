/* Exercise the actual browser helpers without a browser or a DOM shim. */
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync(require('node:path').join(__dirname,'../site/assets/app.js'),'utf8');
const start=source.indexOf('  const resourceSection =');
const end=source.indexOf('  const codeLink =',start);
const sandbox={lang:'en',t:key=>({datasetsBenchmarks:'Datasets & Benchmarks',affiliationSource:'Affiliation source ↗'}[key]||key),topicName:topic=>sandbox.lang==='zh'?topic.nameZh:topic.name,esc:value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),safe:url=>/^https?:\/\//.test(url||'')?url:'#'};
vm.createContext(sandbox);
vm.runInContext(source.slice(start,end)+'\nthis.helpers={displayTags,sectionPath,affiliationHTML};',sandbox);
const {displayTags,sectionPath,affiliationHTML}=sandbox.helpers;
test('Agent/Agents are equivalent in both languages, while other tags remain',()=>{
  const topic={id:'agent',name:'Agents',nameZh:'Agents'};
  const paper={tags:['Agent','AGENTS','VLM','VLM','LLM']};
  for(const language of ['en','zh']){
    sandbox.lang=language;
    assert.equal(JSON.stringify(displayTags(paper,topic)),JSON.stringify(['VLM','LLM']));
  }
  assert.equal(JSON.stringify(displayTags(paper,{id:'retrieval',name:'Retrieval',nameZh:'检索'})),JSON.stringify(['Agent','VLM']));
});
test('Nested memberships have distinct selectable paths',()=>{
  assert.equal(sectionPath({section:'Datasets & Benchmarks',subsection:'Navigation'}),'Datasets & Benchmarks / Navigation');
  assert.equal(sectionPath({section:'General'}),'General');
});
test('Institution display is optional, escaped and sourced',()=>{
  assert.equal(affiliationHTML({}), '');
  const paper={affiliations:['University <script>x</script>','Research & Lab'],affiliationSource:{url:'https://arxiv.org/html/2401.00001'}};
  assert.ok(affiliationHTML(paper,true).includes('&lt;script&gt;'));
  assert.ok(!affiliationHTML(paper).includes('<script>'));
  assert.ok(affiliationHTML(paper).includes('https://arxiv.org/html/2401.00001'));
});
