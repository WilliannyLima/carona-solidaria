export function differentPoints(origin,destination){return String(origin)!==String(destination)}
export function validSeats(seats,vehicleSeats){return Number(seats)>=1&&Number(seats)<=Number(vehicleSeats)&&Number(seats)<=6}
export function matchingPasswords(password,confirmation){return password===confirmation&&password.length>0}
export function validPlate(value){return /^[A-Z]{3}-?\d[A-Z0-9]\d{2}$/i.test(value.trim())}
export function futureWithin30Days(value,now=new Date()){const date=new Date(value);return date>now&&date<=new Date(now.getTime()+30*86400000)}
export function apiFieldErrors(error){const data=error?.data||error?.response?.data||{};return Object.fromEntries(Object.entries(data).filter(([key])=>Array.isArray(data[key])).map(([key,value])=>[key,value[0]]))}
