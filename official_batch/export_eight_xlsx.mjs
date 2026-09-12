import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {createRequire} from 'node:module';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const requireRuntime = createRequire(path.join(root, 'tmp/eight_export/package.json'));
const {Workbook, SpreadsheetFile} = await import(pathToFileURL(requireRuntime.resolve('@oai/artifact-tool')).href);
const folder = path.resolve(process.argv[2]);
const data = JSON.parse(await fs.readFile(path.join(folder,'workbook_data.json'),'utf8'));
const wb = Workbook.create();
const summary = wb.worksheets.add('策略与数量汇总');
const detail = wb.worksheets.add('逐局官方记录');
function table(sheet, row, header, rows, name) {
  const matrix = [header,...rows];
  const area = sheet.getRangeByIndexes(row-1,0,matrix.length,header.length);
  area.values = matrix;
  area.format.font = {name:'Microsoft YaHei',size:10,color:'#172338'};
  area.format.rowHeight = 24;
  area.format.verticalAlignment = 'center';
  sheet.getRangeByIndexes(row-1,0,1,header.length).format = {
    fill:'#20364D',font:{name:'Microsoft YaHei',size:10,bold:true,color:'#FFFFFF'},
    horizontalAlignment:'center',verticalAlignment:'center',rowHeight:30,
  };
  if (rows.length) sheet.tables.add(area,true,name);
}
summary.showGridLines = false;
detail.showGridLines = false;
summary.tabColor = '#20364D';
summary.getRange('A2').values = [[`官方${data.candidate_count || data.overall_rows.length}策略持续测试`]];
summary.getRange('A2').format.font = {name:'Microsoft YaHei',size:15,bold:true,color:'#172338'};
summary.getRange('A3').values = [[`更新：${data.status.updated}。每轮刷新Excel；CSV每局刷新。`]];
summary.getRange('A4').values = [['平均秒/个越小越好；失败单列。共同数量组均值对该问全部候选共有的数量组等权平均。']];
summary.getRange('A5').values = [['官方独立随机地图；数量相同也可能布局不同。先看全清率，再看均值、尾部和样本覆盖。']];
table(summary,7,data.overall_header,data.overall_rows,'PolicyOverview');
const overallEnd=7+data.overall_rows.length;
const groupStart=overallEnd+5;
summary.getRange(`F8:F${overallEnd}`).setNumberFormat('0.0%');
summary.getRange(`G8:J${overallEnd}`).setNumberFormat('0.00');
summary.getRange(`A${groupStart-2}`).values = [['按干扰源数量汇总（完整逐局数据见第二张表）']];
summary.getRange(`A${groupStart-2}`).format.font = {name:'Microsoft YaHei',size:13,bold:true};
const groupRows = data.group_rows.map(row => {
  const r=[...row];
  // Avoid Excel's 32767-character cell limit. Raw CSV/JSON keep all values.
  r[11] = String(r[11]).split(' / ').slice(-12).join(' / ');
  r[12] = String(r[12]).split(' / ').slice(-12).join(' / ');
  return r;
});
const groupHeader = [...data.group_header];
groupHeader[11] = '最近12局平均秒/个';
groupHeader[12] = '最近12局总虚拟秒';
table(summary,groupStart,groupHeader,groupRows,'CountGroups');
if(groupRows.length) {
  summary.getRange(`G${groupStart+1}:K${groupStart+groupRows.length}`).setNumberFormat('0.00');
  summary.getRange(`L${groupStart+1}:M${groupStart+groupRows.length}`).format.wrapText=true;
  summary.getRange(`A${groupStart+1}:M${groupStart+groupRows.length}`).format.rowHeight=46;
}
summary.getRange('A7:M'+(groupStart+groupRows.length)).format.columnWidth=14;
summary.getRange('B7:B'+(groupStart+groupRows.length)).format.columnWidth=36;
summary.getRange('K7:K'+(groupStart+groupRows.length)).format.columnWidth=23;
summary.getRange('L7:M'+(groupStart+groupRows.length)).format.columnWidth=47;
summary.freezePanes.freezeRows(7);
detail.getRange('A2').values = [['逐局官方记录']];
detail.getRange('A2').format.font={name:'Microsoft YaHei',size:15,bold:true};
detail.getRange('A3').values = [['来源：官方模拟器演练结束页与本机官方接口响应。案例编号和证据目录可追溯每一局。']];
detail.getRange('A4').values = [['总虚拟秒包含失败动作与退出；程序实际秒是墙钟时间。未取得的官方数值留空。']];
table(detail,6,data.detail_header,data.detail_rows,'OfficialRuns');
const last=6+data.detail_rows.length;
detail.getRange(`A6:R${last}`).format.columnWidth=15;
detail.getRange(`C6:C${last}`).format.columnWidth=29;
detail.getRange(`D6:D${last}`).format.columnWidth=23;
detail.getRange(`N6:N${last}`).format.columnWidth=27;
detail.getRange(`O6:P${last}`).format.columnWidth=30;
detail.getRange(`Q6:R${last}`).format.columnWidth=55;
if(data.detail_rows.length) detail.getRange(`I7:K${last}`).setNumberFormat('0.00');
detail.freezePanes.freezeRows(6);
detail.freezePanes.freezeColumns(3);
wb.recalculate();
console.log((await wb.inspect({kind:'table',range:`策略与数量汇总!A7:L${overallEnd}`,include:'values,formulas',tableMaxRows:data.overall_rows.length+1,tableMaxCols:12,maxChars:5000})).ndjson);
console.log((await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#NUM!',options:{useRegex:true,maxResults:20},maxChars:1000})).ndjson);
if(process.argv.includes('--preview')) {
  for(const [name,range,file] of [['策略与数量汇总',`A1:L${overallEnd}`,'summary_preview.png'],['逐局官方记录',`A1:N${Math.min(last,15)}`,'detail_preview.png']]) {
    const png=await wb.render({sheetName:name,range,scale:1.5,format:'png'});
    await fs.writeFile(path.join(folder,file),new Uint8Array(await png.arrayBuffer()));
  }
}
const xlsx=await SpreadsheetFile.exportXlsx(wb);
const temp=path.join(folder,'官方策略成绩_写入中.xlsx');
await xlsx.save(temp);
try { await fs.rename(temp,path.join(folder,'官方策略成绩.xlsx')); }
catch(error) {
  if(!['EPERM','EACCES','EBUSY'].includes(error.code)) throw error;
  await fs.rename(temp,path.join(folder,'官方策略成绩_最新.xlsx'));
}
console.log(`Exported ${data.detail_rows.length} official attempts.`);
