export interface FlightStatus {
  flightNumber: string;
  airline: string;
  origin: string;
  destination: string;
  scheduledDeparture: Date;
  actualDeparture?: Date;
  delayMinutes: number;
  status: 'on_time' | 'delayed' | 'cancelled' | 'unknown';
}

export interface IFlightDataAdapter {
  getFlightStatus(flightNumber: string, date: string): Promise<FlightStatus>;
  getDelayProbability(route: string, airline: string, season: string): Promise<number>;
}
