import {data} from "../lib/data";
// Preserve the original download route for existing readers.
export function GET() { return Response.json({station:"cro-plus",from:data.first,to:data.last,days:data.days,mode:data.mode}); }
