import { settings } from './settings.ts';
import { makeApplication } from './app.ts';
const config=settings();
const {server}=makeApplication(config);
server.listen(config.port,config.host,()=>console.log('handoff server listening on '+config.port));
