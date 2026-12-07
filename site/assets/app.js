'use strict';
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  function abstractText(value){
    let text=String(value??''), previous;
    do{previous=text;text=text.replace(/\\(?:textit|textbf|textrm|textsf|texttt|emph)\{([^{}]*)\}/g,'$1');}while(text!==previous);
    return text;
  }
  const safe = url => /^https?:\/\//i.test(url || '') ? esc(url) : '#';
  const base = new URL($('meta[name="app-base"]')?.content || './', document.baseURI);
  const storage = {get(k, fallback){try{return JSON.parse(localStorage.getItem(k)) ?? fallback;}catch{return fallback;}},set(k,v){try{localStorage.setItem(k,JSON.stringify(v));}catch{}}};
  const storedLanguage = storage.get('eo-language', 'en');
  let lang = ['en', 'zh'].includes(storedLanguage) ? storedLanguage : 'en';
  const storedSaved = storage.get('eo-saved', []);
  const saved = new Set(Array.isArray(storedSaved) ? storedSaved.filter(id => typeof id === 'string') : []);
  const state = {query:'', topic:'', section:'', year:'', code:false, saved:false, sort:'oldest', page:1};
  const pageSize = 24;
  let catalog, activePaper, toastTimer, searchTimer, dialogOpener;
  const icons = ['◈','▧','◎','⌁','✧','◫','▦','⌖','⇄','▤','↗','◩','◌','◇','△','⌗','⊕','▷','❧','⊞','◍'];
  const i18n = {
    en:{library:'Research library',about:'About the atlas',heroDescription:'Research at the frontier of Earth observation.',collectionLabel:'THE COLLECTION',browseTopics:'Browse by topic',readingList:'My reading list',sidebarNote:'Big ideas, grounded in a changing planet.',searchLabel:'Search the library',searchPlaceholder:'Search papers, methods, authors…',year:'Year',subtopic:'Subtopic',allYears:'All years',allSubtopics:'All subtopics',withCode:'With code',sort:'Sort',oldest:'Oldest first',newest:'Newest first',az:'Title A–Z',allResearch:'All research',reset:'Reset filters ↺',noResults:'No papers found',trySearch:'Try a broader search or choose another topic.',aboutLabel:'ABOUT THE ATLAS',aboutTitle:'A wider view.<br><em>A closer read.</em>',aboutCopy:'Explore methods, datasets, and applications across Earth observation.',contribute:'Help grow the collection',footer:'Open knowledge, for a planet we share.',readGuide:'Read field notes',paper:'Paper',code:'Code',question:'The question',method:'The approach',contribution:'Why it matters',guide:'AI field notes',abstract:'Paper abstract',researchBrief:'Research brief',originalOverview:'alphaXiv paper page',viewPaper:'Read paper',save:'Save to reading list',unsave:'Remove from reading list',savedToast:'Saved to your reading list',removedToast:'Removed from your reading list',copied:'Citation copied',copyFail:'Copy unavailable — use the citation text below.',copyCitation:'Copy BibTeX',permalink:'Open permanent page ↗',source:'Source',guideNote:'AI-generated reading guide, independently based on the source below.',showing:(a,b,n)=>`Showing ${a}–${b} of ${n} papers`,page:(p,n)=>`Page ${p} of ${n}`,prev:'← Previous',next:'Next →',allTopics:'All topics',loadError:'The collection could not be loaded. Please reload the page or browse the GitHub repository.',limitedBasis:'Based on author project materials',arxivBasis:'Based on the paper abstract',updated:'Updated',back:'← Back to the collection',skipPapers:'Skip to papers',skipPaper:'Skip to paper',home:'Advanced Earth Observation home',mainNav:'Main navigation',topicNav:'Topic navigation',researchTopics:'Research topics',resultsPages:'Results pages',guideLanguage:'Guide language',switchLanguage:'Switch to Chinese',closeDetails:'Close paper details',expandTopics:'Show topics',collapseTopics:'Hide topics',loading:'Loading the collection…',citePaper:'Cite this paper',fieldNotes:'PAPER FIELD NOTES',authorMaterials:'Author materials'},
    zh:{library:'论文库',about:'关于本站',heroDescription:'探索地球观测的研究前沿。',collectionLabel:'探索论文库',browseTopics:'按主题浏览',readingList:'我的阅读清单',sidebarNote:'立足地球，连接新的研究视野。',searchLabel:'搜索论文库',searchPlaceholder:'搜索论文、方法、作者或中文导读…',year:'年份',subtopic:'子主题',allYears:'全部年份',allSubtopics:'全部子主题',withCode:'含代码',sort:'排序',oldest:'时间升序',newest:'最新优先',az:'标题 A–Z',allResearch:'全部研究',reset:'重置筛选 ↺',noResults:'没有找到相关论文',trySearch:'试试更宽泛的关键词，或选择其他研究主题。',aboutLabel:'关于研究地图',aboutTitle:'拓宽研究视野，<br><em>深入每篇论文。</em>',aboutCopy:'浏览地球观测研究中的方法、数据集与应用。',contribute:'一起完善这份研究地图',footer:'开放知识，连接我们共同的地球。',readGuide:'阅读导读',paper:'论文',code:'代码',question:'研究问题',method:'核心方法',contribution:'研究价值',guide:'AI 论文导读',abstract:'论文摘要',researchBrief:'研究简介',originalOverview:'alphaXiv 原文入口',viewPaper:'阅读论文',save:'加入阅读清单',unsave:'移出阅读清单',savedToast:'已加入阅读清单',removedToast:'已移出阅读清单',copied:'已复制 BibTeX',copyFail:'暂时无法复制，请复制下方引用文本。',copyCitation:'复制 BibTeX',permalink:'打开独立详情页 ↗',source:'来源',guideNote:'AI 导读，依据以下来源独立生成。',showing:(a,b,n)=>`共 ${n} 篇，当前显示 ${a}–${b} 篇`,page:(p,n)=>`第 ${p} / ${n} 页`,prev:'← 上一页',next:'下一页 →',allTopics:'全部主题',loadError:'论文库暂时加载失败。请刷新页面，或前往 GitHub 仓库浏览。',limitedBasis:'依据作者项目材料',arxivBasis:'依据论文摘要',updated:'更新于',back:'← 返回论文库',skipPapers:'跳转到论文',skipPaper:'跳转到论文正文',home:'Advanced Earth Observation 首页',mainNav:'主导航',topicNav:'主题导航',researchTopics:'研究主题',resultsPages:'结果分页',guideLanguage:'导读语言',switchLanguage:'Switch to English',closeDetails:'关闭论文详情',expandTopics:'展开主题',collapseTopics:'收起主题',loading:'正在加载论文库…',citePaper:'引用本文',fieldNotes:'论文导读',authorMaterials:'作者材料'}
  };
  Object.assign(i18n.en, {
    datasetsBenchmarks:'Datasets & Benchmarks', affiliationSource:'Affiliation source ↗',
    highlightsNav:'Update picks', updateLabel:'THE LATEST REPOSITORY UPDATE',
    highlightsTitle:'A few papers to start with.', highlightsDescription:'latest papers',
    globeLabel:'Interactive Earth. Drag or use left and right arrow keys to rotate.',
    alphaXivAttribution:'Reproduced from', guideLoading:'Loading the overview…',
    guideLoadError:'The overview could not be loaded. Read it on alphaXiv.',
    visitorMap:'Visitor locations and page views', visitorLoading:'Loading visitor map…',
    visitorUnavailable:'Open the visitor map on MapMyVisitors.'
  });
  Object.assign(i18n.zh, {
    datasetsBenchmarks:'数据集与基准', affiliationSource:'单位来源 ↗',
    highlightsNav:'更新精选', updateLabel:'本次更新精选',
    highlightsTitle:'从这几篇开始探索。', highlightsDescription:'最新论文',
    globeLabel:'交互地球。拖动鼠标或使用左右方向键旋转。',
    alphaXivAttribution:'转载自', guideLoading:'正在加载导读…',
    guideLoadError:'导读暂时加载失败，可前往 alphaXiv 阅读。',
    visitorMap:'访客地域分布与访问量', visitorLoading:'正在加载访客地图…',
    visitorUnavailable:'前往 MapMyVisitors 查看访客地图。'
  });
  const t = key => i18n[lang][key] ?? key;
  const topicName = topic => lang === 'zh' ? topic.nameZh : topic.name;
  const href = p => new URL(`papers/${encodeURIComponent(p.id)}/`, base).href;
  const topicFor = id => catalog.topics.find(x => x.id === id);
  const resourceSection = 'Datasets & Benchmarks';
  const sectionPath = m => m.section + (m.subsection ? ' / ' + m.subsection : '');
  const sectionLabel = value => value.replace(resourceSection, t('datasetsBenchmarks'));
  function tagKey(value){return String(value).normalize('NFKC').toLowerCase().replace(/[^a-z0-9\u4e00-\u9fff]/g,'').replace(/^agents$/,'agent').replace(/^foundationmodels?$/,'foundationmodel').replace(/^embeddings$/,'embedding');}
  function displayTags(p,topic){
    const seen=new Set([tagKey(topicName(topic)),...({agent:['agent'],pretraining:['foundationmodel'],embeddings:['embedding']}[topic.id]||[])]);
    return (p.tags||[]).filter(tag=>{const key=tagKey(tag);if(seen.has(key))return false;seen.add(key);return true;}).slice(0,2);
  }
  function affiliationHTML(p,compact=false){
    if(!p.affiliations?.length)return '';
    const names=p.affiliations.join(' · ');
    if(compact)return `<p class="card-affiliations" title="${esc(names)}">${esc(names)}</p>`;
    return `<div class="paper-affiliations"><p class="affiliation-list">${esc(names)}</p><a class="affiliation-source" href="${safe(p.affiliationSource?.url)}" target="_blank" rel="noopener noreferrer">${esc(t('affiliationSource'))}</a></div>`;
  }
  const codeLink = p => p.links.find(x => /code/i.test(x.label));
  const paperLink = p => p.links.find(x => /paper/i.test(x.label))?.url || p.metadataSource;
  const isAlphaXiv = url => {try{return /^(www\.)?alphaxiv\.org$/i.test(new URL(url).hostname);}catch{return false;}};
  const alphaLink = p => {const url=p.alphaXivUrl||p.guide?.source?.languages?.en?.url;return isAlphaXiv(url)&&/^\/abs\//.test(new URL(url).pathname)?url:null;};
  const importedGuide = p => p.guide?.basis==='alphaxiv-overview';
  const richGuide = p => importedGuide(p)||(p.guide?.basis==='paper'&&p.guide?.format==='longform-v1');
  const guideSource = (p,selected=lang) => importedGuide(p) ? p.guide.source.languages[selected].url+'#overview' : p.guide?.source?.url || p.guideSource || p.abstractSourceUrl || p.metadataSource;
  const guidePreview = (p,selected=lang) => p.guide?.[selected]?.summary || p.guide?.[selected]?.method || p.abstract || '';
  const guideRequests = new Map();
  function syncSavedButtons(){
    $$('[data-save]').forEach(button=>{
      const selected=saved.has(button.dataset.save);
      const label=t(selected?'unsave':'save');
      button.setAttribute('aria-pressed',String(selected));
      button.setAttribute('aria-label',label);
      if(!button.classList.contains('bookmark')){button.textContent=label;button.dataset.i18n=selected?'unsave':'save';}
    });
  }
  function syncGuideLanguage(root=document, selected=lang){
    $$('[data-guide-content]',root).forEach(el=>el.hidden=el.dataset.guideContent!==selected);
    $$('[data-guide-lang]',root).forEach(button=>button.setAttribute('aria-pressed',String(button.dataset.guideLang===selected)));
    $$('.guide-provenance[data-guide-origin="alphaxiv"]',root).forEach(el=>{const url=el.getAttribute('data-source-'+selected);if(url&&$('a',el))$('a',el).href=url;});
  }
  function chronology(p){
    const arxiv=String(p.arxiv||'').replace(/v\d+$/,'');
    const modern=arxiv.match(/^(\d{2})(\d{2})\.(\d+)$/);
    const legacy=arxiv.match(/^[a-z.-]+\/(\d{2})(\d{2})(\d{3})$/i);
    const match=modern||legacy;
    if(match)return `${Number(match[1])<91?'20':'19'}${match[1]}-${match[2]}-00|${match[3].padStart(6,'0')}`;
    const published=String(p.published||'').match(/^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?/);
    return `${published?.[1]||p.year||9999}-${published?.[2]||'12'}-${published?.[3]||'31'}|999999`;
  }
  function comparePapers(a,b){
    if(state.sort==='title')return a.title.localeCompare(b.title);
    if(!a.year||!b.year){if(a.year!==b.year)return a.year?-1:1;}
    const order=Number(a.year||9999)-Number(b.year||9999)||chronology(a).localeCompare(chronology(b));
    return (state.sort==='newest'?-1:1)*order||a.title.localeCompare(b.title);
  }
  const bookmark = p => `<button class="bookmark" type="button" data-save="${esc(p.id)}" aria-pressed="${saved.has(p.id)}" aria-label="${esc(t(saved.has(p.id)?'unsave':'save'))}"><svg viewBox="0 0 16 19" aria-hidden="true"><path d="M3 1.5h10v15l-5-3-5 3z"/></svg></button>`;
  function toast(message){const el=$('#toast');if(!el)return;el.textContent=message;el.classList.add('visible');clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.classList.remove('visible'),2400);}
  function translateUI(){
    document.documentElement.lang=lang==='zh'?'zh-CN':'en';
    $$('[data-i18n]').forEach(el=>el.textContent=t(el.dataset.i18n));
    $$('[data-i18n-html]').forEach(el=>el.innerHTML=t(el.dataset.i18nHtml));
    $$('[data-i18n-aria]').forEach(el=>el.setAttribute('aria-label',t(el.dataset.i18nAria)));
    const input=$('#search');if(input)input.placeholder=t('searchPlaceholder');
    if(!catalog&&$('#results-count')&&$('#paper-grid')?.getAttribute('aria-busy')!=='false')$('#results-count').textContent=t('loading');
    const button=$('#language-toggle');
    if(button){button.innerHTML=lang==='en'?'中文 <span>↔ EN</span>':'EN <span>↔ 中文</span>';button.setAttribute('aria-label',t('switchLanguage'));}
    const yearOption=$('#year-filter option[value=""]');if(yearOption)yearOption.textContent=t('allYears');
    const mobile=$('#mobile-topics-toggle');if(mobile)mobile.setAttribute('aria-label',t(mobile.getAttribute('aria-expanded')==='true'?'collapseTopics':'expandTopics'));
    if(catalog&&$('#build-date'))$('#build-date').textContent=`${t('updated')} ${catalog.updatedAt}`;
    $$('.guide-languages').forEach(el=>el.setAttribute('aria-label',t('guideLanguage')));
    syncSavedButtons();
    if(catalog)renderHighlights();
  }
  function prepareStandalone(){
    const article=$('.paper-detail.standalone');if(!article)return;
    const skip=$('.skip-link');if(skip)skip.dataset.i18n='skipPaper';
    const abstractHeading=$('.detail-section h2',article);
    $('.abstract-text',article)?.setAttribute('lang','en');
    if(abstractHeading)abstractHeading.dataset.i18n=abstractHeading.textContent.trim()==='Paper abstract'?'abstract':'researchBrief';
    const cite=$('#citation-text')?.closest('section')?.querySelector('h2');if(cite)cite.dataset.i18n='citePaper';
    const primary=$('.detail-links .primary',article);if(primary)primary.dataset.i18n='viewPaper';
    $$('.detail-links a',article).filter(a=>isAlphaXiv(a.href)).forEach(a=>a.dataset.i18n='originalOverview');
    const provenance=$('.guide-provenance',article);
    if(provenance&&!provenance.dataset.guideOrigin){
      const source=$('a',provenance);
      provenance.replaceChildren();
      const note=document.createElement('span');note.dataset.i18n='guideNote';provenance.append(note,document.createElement('br'));
      const label=document.createElement('span');label.dataset.i18n='source';provenance.append(label,document.createTextNode(': '));if(source)provenance.append(source);
    }
    const brand=$('.brand');if(brand)brand.dataset.i18nAria='home';
    syncGuideLanguage(article);
  }
  function renderHighlights(){
    const section=$('#highlights'), grid=$('#highlights-grid');
    if(!section||!grid||!catalog.highlights?.papers?.length)return;
    const selection=catalog.highlights;
    $('#highlights-date').textContent=selection.updatedAt;
    $('#highlights-date').dateTime=selection.updatedAt;
    grid.innerHTML=selection.papers.map((pick,index)=>{
      const p=catalog.papers.find(p=>p.id===pick.id);
      if(!p)return '';
      const topic=topicFor(p.topics[0]);
      const title=p.title.replace(/\$\\infty\$/g,'∞');
      return `<article class="highlight-card" data-highlight="${esc(p.id)}"><div class="highlight-top"><span class="highlight-number">${String(index+1).padStart(2,'0')} /</span><span>${esc(p.year)} · ${esc(p.venue)}</span></div><h3><a href="${esc(href(p))}" data-open="${esc(p.id)}" aria-label="${esc(title)}">${esc(pick.label)}</a></h3><p class="highlight-title">${esc(title)}</p><p class="highlight-reason">${esc(pick.reason[lang])}</p><div class="highlight-bottom"><span class="tag">${esc(topicName(topic))}</span><span class="highlight-arrow" aria-hidden="true">↗</span></div></article>`;
    }).join('');
    section.hidden=false;
  }
  function renderTopics(){
    const nav=$('#topic-list');if(!nav)return;
    const all=`<button class="topic-button ${!state.topic?'selected':''}" data-topic="" type="button" aria-pressed="${!state.topic}"><span class="topic-icon" aria-hidden="true">⊞</span><span class="topic-name">${esc(t('allResearch'))}</span><b>${catalog.papers.length}</b></button><div class="topic-separator"></div>`;
    nav.innerHTML=all+catalog.topics.map((topic,i)=>{
      const papers=catalog.papers.filter(p=>p.topics.includes(topic.id));
      const count=papers.filter(p=>p.memberships.some(m=>m.topic===topic.id&&m.section===resourceSection)).length;
      const resourceSelected=state.section===resourceSection||state.section.startsWith(resourceSection+' / ');
      const child=state.topic===topic.id&&count?`<button class="topic-button topic-child ${resourceSelected?'selected':''}" data-topic="${esc(topic.id)}" data-section="${resourceSection}" type="button" aria-pressed="${resourceSelected}"><span class="topic-icon" aria-hidden="true">↳</span><span class="topic-name">${esc(t('datasetsBenchmarks'))}</span><b>${count}</b></button>`:'';
      return `<button class="topic-button ${state.topic===topic.id&&!state.section?'selected':''}" data-topic="${esc(topic.id)}" type="button" aria-pressed="${state.topic===topic.id&&!state.section}"><span class="topic-icon" aria-hidden="true">${icons[i] ?? '◈'}</span><span class="topic-name">${esc(topicName(topic))}</span><b>${papers.length}</b></button>${child}`;
    }).join('');
    $('#saved-count').textContent=[...saved].filter(id=>catalog.papers.some(p=>p.id===id)).length;
  }
  function fillSections(){const el=$('#section-filter');if(!el)return;const sections=state.topic?[...new Set(catalog.papers.flatMap(p=>p.memberships.filter(m=>m.topic===state.topic)).sort((a,b)=>a.sectionOrder-b.sectionOrder||a.line-b.line).flatMap(m=>m.subsection?[m.section,sectionPath(m)]:[m.section]))]:[resourceSection];el.innerHTML=`<option value="">${esc(t('allSubtopics'))}</option>`+sections.filter(s=>s!=='General').map(s=>`<option value="${esc(s)}">${s.includes(' / ')?'↳ ':''}${esc(sectionLabel(s))}</option>`).join('');if(!sections.includes(state.section))state.section='';el.value=state.section;el.disabled=false;}
  function searchData(p){return [p.title,...p.authors,...(p.affiliations||[]),...(p.aliases||[]),p.abstract,...(p.tags||[]),...p.topics.map(x=>{const a=topicFor(x);return `${a.name} ${a.nameZh}`;}),...p.memberships.map(m=>sectionPath(m)),...Object.values(p.guide?.en||{}),...Object.values(p.guide?.zh||{})].join(' ').normalize('NFKC').toLowerCase();}
  function filtered(){const terms=state.query.normalize('NFKC').toLowerCase().trim().split(/\s+/).filter(Boolean);let papers=catalog.papers.filter(p=>(!state.topic||p.topics.includes(state.topic))&&(!state.year||String(p.year)===state.year)&&(!state.section||p.memberships.some(m=>(!state.topic||m.topic===state.topic)&&(m.section===state.section||sectionPath(m)===state.section)))&&(!state.code||codeLink(p))&&(!state.saved||saved.has(p.id))&&terms.every(term=>p.searchText.includes(term)));papers.sort(comparePapers);return papers;}
  function card(p){const topic=topicFor(state.topic||p.topics[0]);const summary=guidePreview(p);return `<article class="paper-card">${bookmark(p)}<div class="card-meta"><span class="year-badge">${esc(p.year||'—')}</span><span class="venue-badge">${esc(p.venue||'Research')}</span></div><h3><a href="${esc(href(p))}" data-open="${esc(p.id)}">${esc(p.title)}</a></h3>${affiliationHTML(p,true)}<p class="card-description">${esc(summary)}</p><div class="card-tags"><span class="tag">${esc(topicName(topic))}</span>${displayTags(p,topic).map(tag=>`<span class="tag">${esc(tag)}</span>`).join('')}</div><div class="card-footer"><button class="guide-button" data-open="${esc(p.id)}" type="button">${esc(t('readGuide'))} <span aria-hidden="true">↗</span></button><div class="external-links"><a href="${safe(paperLink(p))}" target="_blank" rel="noopener noreferrer">${esc(isAlphaXiv(paperLink(p))?'alphaXiv':t('paper'))} ↗</a>${codeLink(p)?`<a href="${safe(codeLink(p).url)}" target="_blank" rel="noopener noreferrer">${esc(t('code'))} ↗</a>`:''}</div></div></article>`;}
  function render(){
    const focused=document.activeElement;const focusKey=focused?.dataset?['topic','page','open','save'].find(key=>focused.dataset[key]!==undefined):null;
    renderTopics();const papers=filtered();const pages=Math.max(1,Math.ceil(papers.length/pageSize));state.page=Math.min(state.page,pages);const start=(state.page-1)*pageSize;$('#paper-grid').setAttribute('aria-busy','false');$('#paper-grid').innerHTML=papers.slice(start,start+pageSize).map(card).join('');$('#empty-state').hidden=!!papers.length;$('#results-title').textContent=state.saved?t('readingList'):state.topic?topicName(topicFor(state.topic)):state.section===resourceSection?t('datasetsBenchmarks'):t('allResearch');$('#results-count').textContent=t('showing')(papers.length?start+1:0,Math.min(start+pageSize,papers.length),papers.length);$('#clear-filters').hidden=!(state.query||state.topic||state.year||state.code||state.saved||state.section);$('#saved-filter').setAttribute('aria-pressed',state.saved);
    const visible=[...new Set([1,pages,state.page-1,state.page,state.page+1])].filter(p=>p>=1&&p<=pages).sort((a,b)=>a-b);let html='';let previous=0;for(const p of visible){if(previous&&p-previous>1)html+='<span class="page-gap">…</span>';html+=`<button type="button" data-page="${p}" class="${p===state.page?'current':''}" ${p===state.page?'aria-current="page"':''} aria-label="${esc(t('page')(p,pages))}">${p}</button>`;previous=p;}$('#pagination').innerHTML=pages>1?`<button type="button" data-page="${state.page-1}" ${state.page===1?'disabled':''}>${esc(t('prev'))}</button>${html}<button type="button" data-page="${state.page+1}" ${state.page===pages?'disabled':''}>${esc(t('next'))}</button>`:'';
    const params=new URLSearchParams();for(const k of ['query','topic','section','year'])if(state[k])params.set(k==='query'?'q':k,state[k]);if(state.code)params.set('code','1');if(state.saved)params.set('saved','1');if(state.sort!=='oldest')params.set('sort',state.sort);if(state.page>1)params.set('page',state.page);history.replaceState(null,'',location.pathname+(params.size?'?'+params:'')+location.hash);
    if(focusKey&&!focused.isConnected){const replacement=$$(`[data-${focusKey}]`).find(el=>el.dataset[focusKey]===focused.dataset[focusKey]&&el.tagName===focused.tagName);replacement?.focus({preventScroll:true});}
  }
  const overviewTags = new Set('p h2 h3 h4 h5 h6 strong b em i u s del code pre blockquote ul ol li dl dt dd table caption thead tbody tfoot tr th td figure figcaption img a br hr sup sub span div video source math semantics annotation mrow mi mn mo mtext mspace msup msub msubsup mfrac msqrt mroot munder mover munderover mtable mtr mtd mfenced menclose mpadded mphantom mstyle'.split(' '));
  function overviewHTML(value){
    const template=document.createElement('template');template.innerHTML=String(value||'');
    const validURL=value=>{try{const u=new URL(value);return ['https:','http:'].includes(u.protocol)&&!u.username&&!u.password;}catch{return false;}};
    const mathAttrs=new Set('display mathvariant stretchy separator fence accent accentunder columnalign rowalign columnspacing rowspacing lspace rspace width height depth notation encoding displaystyle scriptlevel rowspan columnspan'.split(' '));
    for(const el of [...template.content.querySelectorAll('*')]){
      const tag=el.localName;
      if(['script','style','iframe','object','embed','svg','form','input','textarea','select'].includes(tag)){el.remove();continue;}
      if(!overviewTags.has(tag)){el.replaceWith(...el.childNodes);continue;}
      for(const attr of [...el.attributes]){
        const k=attr.name,v=attr.value;
        const url=(tag==='a'&&k==='href'||['img','video','source'].includes(tag)&&['src','poster'].includes(k))&&validURL(v);
        const text=['alt','title'].includes(k);
        const number=['colspan','rowspan','start','value','width','height'].includes(k)&&/^\d{1,5}$/.test(v);
        const math=(tag.startsWith('m')||tag==='annotation')&&mathAttrs.has(k);
        const namespace=tag==='math'&&k==='xmlns'&&v==='http://www.w3.org/1998/Math/MathML';
        if(!(url||text||number||math||namespace))el.removeAttribute(k);
      }
      if(tag==='a'){el.target='_blank';el.rel='noopener noreferrer';}
      if(tag==='img'){el.loading='lazy';el.decoding='async';}
      if(tag==='video'){el.controls=true;el.preload='none';el.setAttribute('playsinline','');}
    }
    return template.innerHTML;
  }
  function guideHTML(p,guideLang=lang){
    const guide=(p.fullGuide||p.guide)?.[guideLang];if(!guide)return '';
    if(richGuide(p)){
      if(guide.html)return `<div class="overview-content" lang="${guideLang==='zh'?'zh-CN':'en'}">${overviewHTML(guide.html)}</div>`;
      if(p.guideError)return `<p class="guide-load-error" role="status"><a href="${safe(guideSource(p,guideLang))}" target="_blank" rel="noopener noreferrer">${esc(t('guideLoadError'))} ↗</a></p>`;
      return `<p class="guide-loading" role="status" aria-busy="true">${esc(t('guideLoading'))}</p>`;
    }
    return `<dl lang="${guideLang==='zh'?'zh-CN':'en'}">${['question','method','contribution'].map(k=>`<div class="guide-part"><dt>${esc(i18n[guideLang][k])}</dt><dd>${esc(guide[k])}</dd></div>`).join('')}</dl>`;
  }
  function provenanceHTML(p){
    if(importedGuide(p))return `<p class="guide-provenance" data-guide-origin="alphaxiv" data-source-en="${safe(guideSource(p,'en'))}" data-source-zh="${safe(guideSource(p,'zh'))}">${esc(t('alphaXivAttribution'))} <a href="${safe(guideSource(p))}" target="_blank" rel="noopener noreferrer">alphaXiv</a></p>`;
    return `<p class="guide-provenance">${esc(t('guideNote'))}<br>${esc(t('source'))}: <a href="${safe(guideSource(p))}" target="_blank" rel="noopener noreferrer">${esc(p.guide?.source?.name||p.abstractSource||t('authorMaterials'))}</a></p>`;
  }
  async function loadPaperGuide(p){
    if(!p.guideUrl||p.fullGuide)return;
    try{
      if(!guideRequests.has(p.id)){
        const url=new URL(p.guideUrl,base);
        if(url.origin!==base.origin||!url.pathname.startsWith(base.pathname+'data/guides/'))throw Error('Invalid overview path');
        const request=fetch(url).then(r=>{if(!r.ok)throw Error('Overview HTTP '+r.status);return r.json();}).then(guide=>{if(guide.id!==p.id||guide.basis!==p.guide.basis||guide.format!==p.guide.format||!richGuide({guide})||!guide.en?.html||!guide.zh?.html)throw Error('Overview identity mismatch');return guide;});
        guideRequests.set(p.id,request);
      }
      p.fullGuide=await guideRequests.get(p.id);p.guideError=false;
    }catch{guideRequests.delete(p.id);p.guideError=true;}
    if(activePaper?.id===p.id&&$('#paper-dialog')?.open){
      const selected=$('#paper-dialog [data-guide-lang][aria-pressed="true"]')?.dataset.guideLang||lang;
      $('#active-guide').innerHTML=guideHTML(p,selected);
    }
  }
  function detail(p){const memberships=[...new Set(p.topics)].map(x=>topicName(topicFor(x)));return `<article class="paper-detail"><div class="detail-meta"><span class="year-badge">${esc(p.year||'—')}</span><span>${esc(p.venue||'Research')}</span><span>·</span><span>${esc(memberships.join(' / '))}</span></div><h2 id="dialog-title" class="detail-title">${esc(p.title)}</h2><p class="author-list">${esc(p.authors.join(' · '))}</p>${affiliationHTML(p)}<div class="detail-links"><a class="detail-link primary" href="${safe(paperLink(p))}" target="_blank" rel="noopener noreferrer">${esc(t('viewPaper'))} ↗</a>${alphaLink(p)?`<a class="detail-link" href="${safe(alphaLink(p)+'#overview')}" target="_blank" rel="noopener noreferrer">${esc(t('originalOverview'))} ↗</a>`:''}${codeLink(p)?`<a class="detail-link" href="${safe(codeLink(p).url)}" target="_blank" rel="noopener noreferrer">${esc(t('code'))} ↗</a>`:''}${p.links.filter(l=>!/paper|code/i.test(l.label)).slice(0,2).map(l=>`<a class="detail-link" href="${safe(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.label)} ↗</a>`).join('')}</div><section class="detail-section"><h3>${esc(t(p.abstractSource?.startsWith('arXiv')?'abstract':'researchBrief'))}</h3><p class="abstract-text" lang="en">${esc(abstractText(p.abstract))}</p></section><section class="detail-section"><div class="detail-section-header"><h3>${esc(t('guide'))}</h3><div class="guide-languages" aria-label="${esc(t('guideLanguage'))}"><button type="button" data-guide-lang="en" aria-pressed="${lang==='en'}">EN</button><button type="button" data-guide-lang="zh" aria-pressed="${lang==='zh'}">中文</button></div></div><div id="active-guide">${guideHTML(p)}</div>${provenanceHTML(p)}</section><div class="detail-bottom"><button type="button" data-copy="${esc(p.id)}">${esc(t('copyCitation'))} ⧉</button><button type="button" data-save="${esc(p.id)}" aria-pressed="${saved.has(p.id)}">${esc(t(saved.has(p.id)?'unsave':'save'))}</button><a href="${esc(href(p))}">${esc(t('permalink'))}</a></div></article>`;}
  function openPaper(id){const p=catalog.papers.find(x=>x.id===id);if(!p)return;activePaper=p;p.guideError=false;$('#dialog-content').innerHTML=detail(p);const dlg=$('#paper-dialog');if(!dlg.open){dialogOpener=document.activeElement;dlg.showModal();}dlg.scrollTop=0;$('#dialog-content').scrollTop=0;loadPaperGuide(p);}
  function bibtex(p){const clean=s=>String(s).replace(/[{}]/g,'');return `@${p.arxiv?'misc':'article'}{${clean(p.id).replace(/[^a-zA-Z0-9]/g,'')},\n  title = {${clean(p.title)}},\n${p.authors.length?'  author = {'+p.authors.map(clean).join(' and ')+'},\n':''}${p.year?'  year = {'+p.year+'},\n':''}${p.arxiv?'  eprint = {'+p.arxiv+'},\n  archivePrefix = {arXiv},\n':''}${p.doi?'  doi = {'+clean(p.doi)+'},\n':''}  url = {${paperLink(p)}}\n}`;}
  async function copyCitation(id){
    const p=catalog?.papers.find(x=>x.id===id);const text=p?bibtex(p):$('#citation-text')?.textContent;if(!text)return;
    try{await navigator.clipboard.writeText(text);toast(t('copied'));}
    catch{
      const focused=document.activeElement;
      const box=document.createElement('textarea');box.value=text;box.style.position='fixed';box.style.opacity='0';document.body.append(box);box.select();
      let copied=false;try{copied=document.execCommand('copy');}catch{}finally{box.remove();focused?.focus({preventScroll:true});}
      if(copied)toast(t('copied'));
      else{toast(t('copyFail'));let pre=$('#citation-fallback');if(!pre){pre=document.createElement('pre');pre.id='citation-fallback';pre.style.whiteSpace='pre-wrap';(document.querySelector('.paper-detail')||document.body).append(pre);}pre.textContent=text;}
    }
  }
  function toggleSave(id){
    if(saved.has(id)){saved.delete(id);toast(t('removedToast'));}else{saved.add(id);toast(t('savedToast'));}
    storage.set('eo-saved',[...saved]);
    if(catalog&&$('#paper-grid'))render();
    syncSavedButtons();
  }
  document.addEventListener('click',event=>{const save=event.target.closest('[data-save]');if(save){toggleSave(save.dataset.save);return;}const copy=event.target.closest('[data-copy]');if(copy){copyCitation(copy.dataset.copy);return;}const open=event.target.closest('[data-open]');if(open&&event.button===0&&!(event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)){event.preventDefault();openPaper(open.dataset.open);return;}const gl=event.target.closest('[data-guide-lang]');if(gl){const l=gl.dataset.guideLang;if(!['en','zh'].includes(l))return;const container=gl.closest('.detail-section');$$('[data-guide-lang]',container).forEach(b=>b.setAttribute('aria-pressed',b.dataset.guideLang===l));const dynamic=$('#active-guide',container);if(dynamic)dynamic.innerHTML=guideHTML(activePaper,l);syncGuideLanguage(container,l);return;}const topic=event.target.closest('[data-topic]');if(topic){state.topic=topic.dataset.topic;state.section=topic.dataset.section||'';state.page=1;fillSections();render();return;}const page=event.target.closest('[data-page]');if(page&&!page.disabled){state.page=Number(page.dataset.page);render();$('#results-title')?.focus({preventScroll:true});$('#library').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});}});
  $('#language-toggle')?.addEventListener('click',()=>{lang=lang==='en'?'zh':'en';storage.set('eo-language',lang);translateUI();if(catalog&&$('#paper-grid')){fillSections();render();if(activePaper&&$('#paper-dialog').open)$('#dialog-content').innerHTML=detail(activePaper);}else{syncGuideLanguage();}});
  $('#dialog-close')?.addEventListener('click',()=>$('#paper-dialog').close());$('#paper-dialog')?.addEventListener('close',()=>{if(dialogOpener?.isConnected)dialogOpener.focus({preventScroll:true});else $$('[data-open]').find(el=>el.dataset.open===activePaper?.id)?.focus({preventScroll:true});});$('#paper-dialog')?.addEventListener('click',event=>{if(event.target===$('#paper-dialog')){const box=event.target.getBoundingClientRect();if(event.clientX<box.left||event.clientX>box.right||event.clientY<box.top||event.clientY>box.bottom)event.target.close();}});
  $('#mobile-topics-toggle')?.addEventListener('click',event=>{const expanded=$('.sidebar').classList.toggle('expanded');event.currentTarget.setAttribute('aria-expanded',expanded);event.currentTarget.setAttribute('aria-label',t(expanded?'collapseTopics':'expandTopics'));});
  function reset(){Object.assign(state,{query:'',topic:'',section:'',year:'',code:false,saved:false,page:1});$('#search').value='';$('#year-filter').value='';$('#code-filter').checked=false;fillSections();render();}
  function prepareVisitorMap(){
    const widget={
      dashboard:'https://mapmyvisitors.com/web/1c9vz',
      script:'https://mapmyvisitors.com/map.js?cl=35566f&w=a&t=tt&d=JvW27hn2jj69n0NTqoOE4M9mTcyMks1vmqacIVHwJ7g&co=0f1b2c&cmo=8aede8&cmn=f0bc75&ct=9caec0'
    };
    if(!widget.script||document.querySelector('#visitor-map-section'))return;
    const footer=document.querySelector('body > footer');if(!footer)return;
    const section=document.createElement('section');
    section.id='visitor-map-section';section.className='visitor-section';
    section.setAttribute('data-i18n-aria','visitorMap');
    section.setAttribute('aria-label',t('visitorMap'));
    section.innerHTML=`<div class="visitor-map-panel"><div id="visitor-map-widget" class="visitor-map-widget" role="group" data-i18n-aria="visitorMap" aria-label="${esc(t('visitorMap'))}"></div><a class="visitor-map-status" href="${widget.dashboard}" target="_blank" rel="noopener noreferrer"><span data-i18n="visitorLoading">${esc(t('visitorLoading'))}</span><span aria-hidden="true">↗</span></a><a class="visitor-provider" href="${widget.dashboard}" target="_blank" rel="noopener noreferrer">MapMyVisitors</a></div>`;
    const about=document.querySelector('#about');
    const aboutCopy=about?.querySelector('.about-copy');
    if(aboutCopy){about.classList.add('has-visitor-map');aboutCopy.before(section);}
    else footer.before(section);
    const status=section.querySelector('.visitor-map-status');
    const unavailable=()=>{status.hidden=false;status.querySelector('span').dataset.i18n='visitorUnavailable';status.querySelector('span').textContent=t('visitorUnavailable');};
    // Local previews must not add visits to the public site's statistics.
    if(location.origin!=='https://earth-insights.github.io'||!location.pathname.startsWith('/Advanced-Earth-Observation/')||navigator.doNotTrack==='1'){unavailable();return;}
    const mount=section.querySelector('#visitor-map-widget');
    const observer=new MutationObserver(()=>{
      const map=mount.querySelector('.mapmyvisitors-map');
      const counter=mount.querySelector('.mapmyvisitors-visitors');
      if(map&&counter?.textContent.trim()){
        status.hidden=true;clearTimeout(timeout);observer.disconnect();
        const link=mount.querySelector('#mapmyvisitors-widget');
        if(link){link.href=widget.dashboard;link.target='_blank';link.rel='noopener noreferrer';}
      }
    });
    observer.observe(mount,{childList:true,characterData:true,subtree:true});
    const timeout=setTimeout(()=>{observer.disconnect();unavailable();},45000);
    const script=document.createElement('script');script.id='mapmyvisitors';
    script.src=widget.script;script.async=true;script.addEventListener('error',()=>{clearTimeout(timeout);observer.disconnect();unavailable();},{once:true});mount.append(script);
  }
  prepareVisitorMap();
  prepareStandalone();
  translateUI();
  if(!$('#paper-grid'))return;
  $('#paper-grid').setAttribute('aria-busy','true');
  $('#paper-grid').innerHTML=Array.from({length:4},()=>'<div class="loading-placeholder" aria-hidden="true"></div>').join('');
  fetch(new URL('data/catalog.json',base)).then(r=>{if(!r.ok)throw Error('HTTP '+r.status);return r.json();}).then(data=>{catalog=data;catalog.papers.forEach(p=>p.searchText=searchData(p));renderHighlights();$('#build-date').textContent=`${t('updated')} ${catalog.updatedAt}`;const years=[...new Set(catalog.papers.map(p=>p.year).filter(Boolean))].sort((a,b)=>b-a);$('#year-filter').innerHTML=`<option value="">${esc(t('allYears'))}</option>`+years.map(y=>`<option value="${y}">${y}</option>`).join('');const params=new URLSearchParams(location.search);state.query=params.get('q')||'';state.topic=catalog.topics.some(x=>x.id===params.get('topic'))?params.get('topic'):'';state.section=params.get('section')||(['benchmarks','large_dataset'].includes(params.get('topic'))?resourceSection:'');state.year=years.some(y=>String(y)===params.get('year'))?params.get('year'):'';state.code=params.get('code')==='1';state.saved=params.get('saved')==='1';state.sort=['oldest','newest','title'].includes(params.get('sort'))?params.get('sort'):'oldest';state.page=Number.isSafeInteger(Number(params.get('page')))&&Number(params.get('page'))>0?Number(params.get('page')):1;$('#search').value=state.query;$('#year-filter').value=state.year;$('#code-filter').checked=state.code;$('#sort').value=state.sort;fillSections();render();$('#search').addEventListener('input',event=>{clearTimeout(searchTimer);searchTimer=setTimeout(()=>{state.query=event.target.value;state.page=1;render();},120);});for(const [id,key] of [['year-filter','year'],['section-filter','section'],['sort','sort']])$('#'+id).addEventListener('change',event=>{state[key]=event.target.value;state.page=1;render();});$('#code-filter').addEventListener('change',event=>{state.code=event.target.checked;state.page=1;render();});$('#saved-filter').addEventListener('click',()=>{state.saved=!state.saved;state.page=1;render();});$('#clear-filters').addEventListener('click',reset);$('#empty-reset').addEventListener('click',reset);document.addEventListener('keydown',event=>{if(event.key==='/'&&!event.defaultPrevented&&!(event.ctrlKey||event.metaKey||event.altKey)&&!document.activeElement.isContentEditable&&!['INPUT','TEXTAREA','SELECT'].includes(document.activeElement.tagName)&&!$('#paper-dialog').open){event.preventDefault();$('#search').focus();}});}).catch(error=>{console.error('Catalog loading failed',error);$('#paper-grid').setAttribute('aria-busy','false');$('#paper-grid').innerHTML=`<div class="error-state" role="alert"><span data-i18n="loadError">${esc(t('loadError'))}</span> <a href="https://github.com/earth-insights/Advanced-Earth-Observation">GitHub ↗</a></div>`;$('#results-count').textContent='';});
})();
