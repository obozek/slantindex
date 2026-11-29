import { dayPackets } from "../../lib/days";

export function getStaticPaths() {
  return dayPackets.map(packet => ({ params: { date: packet.date }, props: { packet } }));
}
export function GET({ props }: { props: { packet: typeof dayPackets[number] } }) {
  return Response.json(props.packet);
}
