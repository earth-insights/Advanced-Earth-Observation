/* Exercise the actual browser helpers without a browser or a DOM shim. */
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync(require('node:path').join(__dirname,'../site/assets/app.js'),'utf8');
const start=source.indexOf('  const sectionPath =');
const end=source.indexOf('  const codeLink =',start);
const sandbox={lang:'en',topicName:topic=>sandbox.lang==='zh'?topic.nameZh:topic.name,esc:value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),safe:url=>/^https?:\/\//.test(url||'')?url:'#'};
vm.createContext(sandbox);
vm.runInContext(source.slice(source.indexOf('  const i18n ='),source.indexOf('  const topicName =')),sandbox);
vm.runInContext(source.slice(start,end)+'\nthis.helpers={displayTags,sectionPath,affiliationHTML};',sandbox);
const {displayTags,sectionPath,affiliationHTML}=sandbox.helpers;
const navigationStart=source.indexOf('  function renderTopics(){');
const navigationEnd=source.indexOf('  function searchData(',navigationStart);
vm.runInContext(source.slice(navigationStart,navigationEnd)+'\nthis.navigation={renderTopics,fillSections};',sandbox);

function navigationFixture(topic='',section=''){
  const nodes={'#topic-list':{innerHTML:''},'#saved-count':{textContent:''},'#section-filter':{innerHTML:'',value:'',disabled:false}};
  Object.assign(sandbox,{
    lang:'en',$:selector=>nodes[selector],state:{topic,section},saved:new Set(),icons:['◈'],
    catalog:{topics:[{id:'agent',name:'Agents',nameZh:'Agents'}],papers:[
      {id:'method',topics:['agent'],memberships:[{topic:'agent',section:'Tool Use',subsection:'Workflows',sectionOrder:1,line:5}]},
      {id:'dataset',topics:['agent'],memberships:[{topic:'agent',section:'Datasets & Benchmarks',sectionOrder:2,line:10}]},
    ]},
  });
  return nodes;
}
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
  assert.equal(sectionPath({section:'Tool Use',subsection:'Workflows'}),'Tool Use / Workflows');
  assert.equal(sectionPath({section:'General'}),'General');
});
test('Institution display is optional and escaped without a visible source link',()=>{
  assert.equal(affiliationHTML({}), '');
  const paper={affiliations:['University <script>x</script>','Research & Lab'],affiliationSource:{url:'https://arxiv.org/html/2401.00001'}};
  assert.ok(affiliationHTML(paper,true).includes('&lt;script&gt;'));
  assert.ok(!affiliationHTML(paper).includes('<script>'));
  assert.ok(!affiliationHTML(paper).includes('<a '));
  assert.ok(!affiliationHTML(paper).includes('affiliation-source'));
});

test('Datasets use the ordinary subtopic selector without a separate sidebar entry',()=>{
  const nodes=navigationFixture('agent','Datasets & Benchmarks');
  sandbox.navigation.renderTopics();sandbox.navigation.fillSections();
  const nav=nodes['#topic-list'].innerHTML,select=nodes['#section-filter'];
  assert.equal((nav.match(/<button /g)||[]).length,2);
  assert.ok(!nav.includes('Datasets')&&!nav.includes('topic-child'));
  assert.ok(nav.includes('data-topic="agent" type="button" aria-pressed="true"'));
  assert.ok(select.innerHTML.includes('<option value="Tool Use">Tool Use</option>'));
  assert.ok(select.innerHTML.includes('<option value="Datasets &amp; Benchmarks">Datasets &amp; Benchmarks</option>'));
  assert.ok(select.innerHTML.includes('Tool Use / Workflows'));
  assert.ok(!select.innerHTML.includes('Datasets &amp; Benchmarks / '));
  assert.equal(select.value,'Datasets & Benchmarks');assert.equal(select.disabled,false);
});

test('Datasets & Benchmarks keeps its English label in both language modes',()=>{
  const nodes=navigationFixture('agent','Datasets & Benchmarks');
  for(const language of ['en','zh']){
    sandbox.lang=language;sandbox.navigation.fillSections();
    assert.ok(nodes['#section-filter'].innerHTML.includes('<option value="Datasets &amp; Benchmarks">Datasets &amp; Benchmarks</option>'));
    assert.ok(!nodes['#section-filter'].innerHTML.includes('数据集与基准'));
    assert.equal(nodes['#section-filter'].value,'Datasets & Benchmarks');
  }
});

test('Old dataset subsection links select the merged parent',()=>{
  const nodes=navigationFixture('agent','Datasets & Benchmarks / Navigation');
  sandbox.navigation.fillSections();
  assert.equal(sandbox.state.section,'Datasets & Benchmarks');
  assert.equal(nodes['#section-filter'].value,'Datasets & Benchmarks');
});

test('All research does not single out datasets as a global subtopic',()=>{
  const nodes=navigationFixture('','Datasets & Benchmarks');sandbox.navigation.fillSections();
  assert.equal(nodes['#section-filter'].innerHTML,'<option value="">All subtopics</option>');
  assert.equal(nodes['#section-filter'].disabled,true);assert.equal(sandbox.state.section,'');
});
