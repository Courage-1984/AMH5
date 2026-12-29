/*
 * The Sync and Mark buttons. A press raises the sync pulse at once and sends an
 * AMH5Event that carries the same instant on the ESP32's clock.
 */

#ifndef BUTTONS_H
#define BUTTONS_H

void buttonsBegin();

/* Call on every pass of the main loop. */
void buttonsPoll();

#endif /* BUTTONS_H */
