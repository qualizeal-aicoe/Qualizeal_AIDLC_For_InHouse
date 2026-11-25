import { StatusBar } from "expo-status-bar";
import DeskScreen from "./src/DeskScreen";
import { DeskClient } from "./src/desk";
import { deskUrl, identityFor, demoAllowed } from "./src/config";

export default function App() {
  return (
    <>
      <DeskScreen makeClient={(who) => new DeskClient(deskUrl(), identityFor(who))} demo={demoAllowed()} />
      <StatusBar style="auto" />
    </>
  );
}
