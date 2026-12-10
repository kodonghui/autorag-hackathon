import { settings } from './settings.ts';
import { makeServer } from './http.ts';
const config=settings();
const {server}=makeServer(config);
server.listen(config.port,config.host,()=>console.log('handoff server listening on '+config.port));
