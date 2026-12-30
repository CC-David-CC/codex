const paths={
 gallery:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
 layers:'m12 3 10 5-10 5L2 8z M2 12l10 5 10-5 M2 16l10 5 10-5',
 pulse:'M2 12h5l3-7 4 14 3-7h5',
 gear:'M4 7h7m5 0h4M4 17h3m5 0h8 M11 5v4h5V5z M7 15v4h5v-4z',
 arrow:'M5 12h14m-6-6 6 6-6 6',next:'m9 5 7 7-7 7',
 search:'M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 1 1 13 0M15.5 15.5 21 21',
 download:'M12 3v12m-5-5 5 5 5-5 M4 15v5h16v-5',close:'M6 6l12 12M6 18 18 6',
 check:'m4 12 5 5L20 6',copy:'M8 8h12v13H8z M15 5V3H3v13h2',
 eye:'M2 12q10-15 20 0-10 15-20 0M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 list:'M4 5h1m4 0h11M4 12h1m4 0h11M4 19h1m4 0h11',
 star:'m12 3 2.8 6 6.5.6-4.8 4.5 1.4 6.7L12 17.5l-5.9 3.3 1.4-6.7-4.8-4.5L9.2 9z',
 upload:'M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5',
 file:'M5 3h9l5 5v13H5zM14 3v6h5M8 13h8m-8 4h5',
 help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4.6 2.5q-1.6 1-1.6 2.5M12 17h.01',
 filter:'M3 6h18 M6 12h12 M10 18h4',menu:'M4 5h16M4 12h16M4 19h16',
 cube:'M12 2 2.8 7v10l9.2 5 9.2-5V7zM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5',
 swap:'M6 20V4m-3 3 3-3 3 3m9-3v16l-3-3m3 3 3-3',play:'M6 3v18l15-9z',
 external:'M14 4h6v6M10 14 20 4M11 4H4v16h16v-7',
 clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3.5 2',
};
function icon(k,n=18){return '<svg aria-hidden="true" width="'+n+'" height="'+n+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[k]+'"/></svg>'}
function sample(x) {
 if(x.asset)return '<div class="art still"><img src="studio/images/'+x.asset+'-base.png" alt=""/></div>';
 const name=x.name.replace(/Craft$/,'');
 const palette={
 Word:['e4e9f9','5061a8','253575'],Grid:['d8efe5','379778','10493f'],Deck:['fae3d7','e07548','9b4631'],
 PDF:['f8e1e6','d0596d','8e2f4a'],Dia:['dbedf5','4692ad','265671'],Photo:['dbebf3','4183b1','28445f'],
 Vector:['ede2f8','9670cc','573787'],Design:['f5e3ef','ab5987','752950'],Fig:['fae7d9','e78744','99522f'],
 CAD:['dfebfc','548cd1','204f7f'],Solid:['e3ece8','57907b','255c50'],Ani:['f4e7ca','d38627','80541e'],
 Film:['e6e0f5','7b68b2','493782'],Sound:['d5eced','348d96','245567'],Light:['f8ead3','d69944','866030'],
 Effect:['e8e5fa','816dd4','483296'],Texture:['f3dfcd','c38149','81401b'],Material:['d4eeeb','389690','125852']
 }[name]||['e0e8eb','5390a6','1c4252'];
 const [b,c,d]=palette.map(x=>'#'+x), w='#fffefa',sun='#f4be59';
 const rect=(x,y,a,h,r=4,t=w)=>'<rect x="'+x+'" y="'+y+'" width="'+a+'" height="'+h+'" rx="'+r+'" fill="'+t+'"/>';
 const circ=(x,y,r,t)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+t+'"/>';
 const path=(a,f='none',s='none',n=2)=>'<path d="'+a+'" fill="'+f+'" stroke="'+s+'" stroke-width="'+n+'"/>';
 const label=(x,y,n,t,col=d,weight=650)=>'<text x="'+x+'" y="'+y+'" font-size="'+n+'" fill="'+col+'" font-weight="'+weight+'">'+t+'</text>';
 const many=(n,f)=>Array.from({length:n},(_,i)=>f(i)).join('');
 const page=rect(106,27,91,100,5,c)+rect(98,19,91,101,5);
 const hill=(h)=>rect(h,24,104,87,6,w)+rect(h+6,30,92,75,2,b)+circ(h+72,49,10,sun)+path('M'+(h+6)+' 83l25-24 21 19 15-9 31 20v16H'+(h+6)+'Z',c)+path('M'+(h+6)+' 90l23-11 22 12 25-13 22 13v14H'+(h+6)+'Z',d);
 const image={
 Word:page+label(110,46,13,'Field notes')+label(110,65,8,'Bring water.',d,450)+many(3,i=>rect(110,75+i*9,[62,51,58][i],2,1,b))+rect(165,62,1.5,8,0,c),
 Grid:rect(75,25,150,93,6)+rect(75,25,150,20,5,d)+rect(75,40,150,5,0,d)+rect(80,91,140,21,2,b)+label(88,39,9,'ITEM',w)+label(181,39,9,'COST',w)+many(3,i=>label(88,61+i*22,10,['Food','Travel','Total'][i])+label(191,61+i*22,10,[40,20,60][i]))+path('M168 46v65M82 68h136','none',b,1),
 Deck:rect(96,23,134,86,5,c)+rect(72,35,141,86,5,w)+label(84,63,16,'Gardens')+rect(85,75,39,3,1,c)+path('M179 109v-32M179 95q-27 0-26-27 26 0 26 27M179 79q1-24 20-25 0 22-20 25',d,d)+path('M164 96h32l-5 18h-22z',c),
 PDF:rect(80,19,82,95,4,c)+rect(88,26,82,94,4,b)+rect(108,28,93,100)+label(119,49,10,'Report Notes')+many(3,i=>rect(119,60+i*8,67-i*6,3,1,b))+rect(155,93,57,24,4,d)+label(170,109,11,'PDF',w),
 Dia:path('M150 57v19H98v13m52-13h52v13','none',d)+rect(111,22,78,36,6,d)+circleLabel(80,87)+circleLabel(183,87)+many(3,i=>circ(133+i*17,40,4,w)),
 Photo:'<g transform="rotate(-9 132 69)">'+hill(85)+'</g><g transform="rotate(8 166 70)">'+hill(119)+'</g>',
 Vector:rect(85,44,90,70,5,c)+circ(176,60,38,d)+path('M138 60h76M176 22v76','none',w,1)+circ(176,60,4,w)+many(4,i=>rect(82+i%2*90,41+Math.floor(i/2)*70,6,6,0,w)),
 Design:page+rect(108,28,71,82,0,b)+circ(165,43,12,c)+label(114,60,16,'FAIR')+label(114,76,9,'You’re invited')+rect(114,89,42,2,1,c),
 Fig:rect(62,36,170,82,8,c)+rect(72,27,170,82,8)+circ(97,51,10,c)+label(114,56,13,'Welcome')+rect(87,74,117,5,2,b)+rect(87,86,79,5,2,b)+path('M200 78l26 12-12 3-4 11z',d),
 CAD:rect(83,34,134,74,1,w)+circ(150,71,20,b)+path('M83 28v-9m0 4h134m0-4v9M73 34h-7m3 0v74m-3 0h7m77-81v88M77 71h146','none',c,1.1)+path('M83 34h134v74H83z','none',d,2)+circ(150,71,18,d)+circ(150,71,16,b),
 Solid:path('M56 68l78-40 106 35v16l-79 42L56 85Z',d)+path('M56 68l105 36v17L56 85z',c)+path('M56 68l78-40 106 35-79 41Z',w)+path('M56 57l77-39 107 35M250 63v16m-4-16h8m-8 16h8','none',c,1)+label(129,46,10,'80 × 50',d),
 Ani:many(6,i=>circ(79+i*26,73+20*Math.cos(i*.75),6+i*2,i===5?d:c))+circ(209,57,10,sun)+many(10,i=>rect(72+i*17,108,10,5,1,i===9?d:w)),
 Film:rect(69,22,162,100,4,d)+rect(78,36,144,71,2,c)+many(11,i=>rect(76+i*14,26,8,5,1,b)+rect(76+i*14,112,8,5,1,b))+label(110,77,19,'Opening',w),
 Sound:rect(55,27,190,90,6,w)+many(2,i=>many(34,j=>{let h=3+Math.round(Math.abs(Math.sin(j*.28+i)*Math.cos(j*1.47))*29);return rect(68+j*4.9,53+38*i-h/2,3,h,1,i?d:c)}))+rect(140,31,1,82,0,'#e38452'),
 Light:hill(94)+path('M146 22v91','none',w,2)+circ(146,69,9,w)+path('M141 69h10m-8-2-2 2 2 2m6-4 2 2-2 2','none',d,1.3),
 Effect:rect(68,25,165,80,6,w)+label(119,74,22,'Hello')+path('M68 119h164','none',c)+many(2,i=>path('M'+(75+149*i)+' 113l6 6-6 6-6-6Z',d))+path('M150 113V95','none',d,1.2),
 Texture:circ(150,71,53,d)+circ(146,67,49,c)+circ(138,60,37,sun)+path('M103 79Q135 99 198 55M108 94Q160 110 198 72','none',w,7),
 Material:path('M127 69q25 0 25 15t29 15','none',d,3)+rect(58,23,81,70,5,w)+rect(58,23,81,17,4,d)+rect(69,49,46,32,3,c)+circ(135,69,5,d)+rect(166,46,76,75,6,w)+rect(166,46,76,17,4,d)+circ(168,98,5,c)+circ(205,92,21,c)+circ(201,87,14,'#61caba')
 }[name]||page;
 function circleLabel(x,y){return rect(x,y,38,27,5,c)+circ(x+19,y+13,5,w)}
 return '<div class="art" style="background:'+b+'"><svg aria-hidden="true" viewBox="0 0 300 145"><g stroke-linejoin="round" stroke-linecap="round">'+image+'</g></svg></div>'
}
