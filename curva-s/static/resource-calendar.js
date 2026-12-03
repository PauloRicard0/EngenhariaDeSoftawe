import {add,dateObj,days,sum} from './util.js';

const DAY_MINUTES=1440;
const minute=value=>Number(value.slice(0,2))*60+Number(value.slice(3,5));
const elapsed=(first,last)=>last-first+(last<first?DAY_MINUTES:0);
const hasAssignment=(person,day)=>(!person.start||person.start<=day)&&(!person.end||day<=person.end);
const absenceOn=(person,day,resources)=>(resources.absences||[]).find(a=>a.person===person.id&&a.start<=day&&day<=a.end);

export const calendarWeekday=(calendar,day)=>(calendar?.weekdays||[]).includes((dateObj(day).getUTCDay()+6)%7);
const ordinaryDay=(calendar,day)=>calendarWeekday(calendar,day)&&!calendar.holidays?.includes(day);
export const officeOpen=(calendar,day)=>calendar?.open_24h===true||ordinaryDay(calendar,day);

export function shiftHours(calendar){
 return sum((calendar?.shifts||[]).map(([from,to])=>elapsed(minute(from),minute(to))))/60;
}

function worksOnShiftDate(person,day,resources){
 if(!hasAssignment(person,day)||absenceOn(person,day,resources))return false;
 if(!person.scale||!person.cycle_start)return true;
 const [work,rest]=person.scale.split('x').map(Number),cycle=work+rest;
 const delta=days(person.cycle_start,day);
 return ((delta%cycle)+cycle)%cycle<work;
}

// The shift belongs to its start date, while capacity is reported in civil-day minutes.
function civilWindows(periods,day,canStart){
 const windows=[];
 for(const [anchor,offset] of [[add(day,-1),-DAY_MINUTES],[day,0]]){
  if(!canStart(anchor))continue;
  for(const [first,last] of periods){
   const start=minute(first)+offset,end=start+elapsed(minute(first),minute(last));
   if(end>0&&start<DAY_MINUTES&&start<end)windows.push([Math.max(0,start),Math.min(DAY_MINUTES,end)]);
  }
 }
 const result=[];
 for(const [start,end] of windows.sort((a,b)=>a[0]-b[0])){
  const previous=result.at(-1);
  if(previous&&previous[1]>start)previous[1]=Math.max(previous[1],end);
  else result.push([start,end]);
 }
 return result;
}

export function officeWindows(calendar,day){
 if(!officeOpen(calendar,day))return [];
 if(calendar.open_24h===true)return [[0,DAY_MINUTES]];
 return civilWindows(calendar.shifts||[],day,anchor=>ordinaryDay(calendar,anchor));
}

export function personWindows(person,day,{calendar,resources}){
 if(!hasAssignment(person,day)||absenceOn(person,day,resources)||!officeOpen(calendar,day))return [];
 const usesCycle=calendar.open_24h===true&&person.scale&&person.cycle_start;
 const shifts=person.shifts?.length?person.shifts:calendar.shifts||[];
 return civilWindows(shifts,day,anchor=>(usesCycle||ordinaryDay(calendar,anchor))&&worksOnShiftDate(person,anchor,resources));
}

export function unavailableReason(person,day,{calendar,resources}){
 if(!hasAssignment(person,day))return 'FORA DA VIGÊNCIA';
 const absence=absenceOn(person,day,resources);
 if(absence)return String(absence.kind||'Ausência').toLocaleUpperCase('pt-BR');
 const usesCycle=calendar.open_24h===true&&person.scale&&person.cycle_start;
 if(!usesCycle&&calendar.holidays?.includes(day))return 'FERIADO';
 if(!usesCycle&&!calendarWeekday(calendar,day))return 'FORA DO CALENDÁRIO';
 return person.scale&&!worksOnShiftDate(person,day,resources)?'FOLGA':'FORA DA ESCALA';
}

export function civilMinute(stamp,day){
 const value=minute(stamp.slice(11,16));
 const stampDay=stamp.slice(0,10);
 return stampDay===day?value:days(day,stampDay)*DAY_MINUTES+value;
}

export function clockOnDay(stamp,day){
 if(!stamp)return '';
 return day&&stamp===add(day,1)+'T00:00'?'24:00':stamp.slice(11,16);
}

export function addClockMinutes(stamp,minutes){
 return new Date(Date.parse(stamp+'Z')+minutes*60000).toISOString().slice(0,16);
}

export function civilSlots(slots,firstDay='',lastDay=''){
 const pieces=[];
 for(const slot of slots){
  if(!slot.start||!slot.end)continue;
  const start=slot.start.slice(0,16),end=slot.end.slice(0,16);
  const startDay=start.slice(0,10),endDay=end.slice(0,10);
  const nominal=civilMinute(end,startDay)-civilMinute(start,startDay);
  if(!(nominal>0))continue;
  const first=firstDay>startDay?firstDay:startDay;
  const last=lastDay&&lastDay<endDay?lastDay:endDay;
  for(let day=first;day<=last;day=add(day,1)){
   const midnight=day+'T00:00',next=add(day,1)+'T00:00';
   const from=start>midnight?start:midnight,to=end<next?end:next;
   const minutes=civilMinute(to,day)-civilMinute(from,day);
   if(minutes>0)pieces.push({day,start:from,end:to,minutes:(slot.minutes??nominal)*minutes/nominal});
  }
 }
 return pieces;
}
