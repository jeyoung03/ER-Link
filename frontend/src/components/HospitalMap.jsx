import { MapContainer, TileLayer, Marker, Popup } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import L from "leaflet";

const ambIcon = L.divIcon({
  html: '<div style="font-size:36px; line-height:1;">🚑</div>',
  className: "",      
  iconSize: [50, 50],
  iconAnchor: [25, 25],
});

const hospitalIcon = L.divIcon({
  html: '<div style="display: inline-flex; align-items: center; justify-content: center; width: 28px; height: 28px; background-color: white; color: green; font-size: 18px; font-weight: bold; border-radius: 6px; line-height: 1;">✚</div>',
  className: "",      
  iconSize: [50, 50],
  iconAnchor: [25, 25],
});   

export default function HospitalMap({ hospital,ambs = {} }) {
  const lat = Number(hospital.location.lat);
  const lon = Number(hospital.location.lon);

  return (
    <MapContainer
      center={[lat, lon]}
      zoom={12}
      style={{ height: "400px", width: "100%" }}
    >
      <TileLayer
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
      />
      <Marker position={[lat, lon]} icon={hospitalIcon}>
        <Popup>{hospital.name}</Popup>
      </Marker>
      {Object.entries(ambs).map(([id, p]) => (
                <Marker key={id} position={[p.lat, p.lon]} icon={ambIcon} >
                <Popup> 구급차 {id}</Popup>
                </Marker>
            ))}
    </MapContainer>
  );
}