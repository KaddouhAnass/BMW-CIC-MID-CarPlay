/* Compile/link-only USB API evidence; never install or execute on a car.
 * Built only with the original, privately licensed QNX sys/usbdi.h.
 * These external functions force native call relocations. main does not
 * invoke them, and this translation unit has no constructor or callback.
 * No device is selected, claimed, opened, reset, or transferred to.
 */
#include <stddef.h>
#include <sys/usbdi.h>

int cic_usb_link_connect(usbd_connect_parm_t *p, struct usbd_connection **c)
{
    return usbd_connect(p, c);
}

int cic_usb_link_disconnect(struct usbd_connection *c)
{
    return usbd_disconnect(c);
}

int cic_usb_link_topology(struct usbd_connection *c, usbd_bus_topology_t *t)
{
    return usbd_topology(c, t);
}

int cic_usb_link_hcd_info(struct usbd_connection *c, usbd_hcd_info_t *i)
{
    return usbd_hcd_info(c, i);
}

int cic_usb_link_hcd_ext_info(struct usbd_connection *c, _uint32 index, usbd_hcd_info_t *i)
{
    return usbd_hcd_ext_info(c, index, i);
}

int cic_usb_link_topology_ext(struct usbd_connection *c, _uint8 bus, usbd_bus_topology_t *t)
{
    return usbd_topology_ext(c, bus, t);
}

/* Compiler-derived layout evidence, not a declaration of the firmware ABI.
 * A distinctive marker and size allow static extraction from the genuine
 * linked ELF. Keep the names/order synchronized with the public auditor.
 */
const unsigned int cic_usb_sdk_layout[] = {
    0x5542534cU, 0x52414c31U, 17U,
    sizeof(void *), sizeof(usbd_connect_parm_t),
    offsetof(usbd_connect_parm_t, path), offsetof(usbd_connect_parm_t, vusb),
    offsetof(usbd_connect_parm_t, vusbd), offsetof(usbd_connect_parm_t, flags),
    sizeof(usbd_bus_topology_t), offsetof(usbd_bus_topology_t, ports),
    sizeof(usbd_port_attachment_t), offsetof(usbd_port_attachment_t, upstream_devno),
    offsetof(usbd_port_attachment_t, upstream_port), offsetof(usbd_port_attachment_t, upstream_port_speed),
    sizeof(usbd_hcd_info_t), offsetof(usbd_hcd_info_t, controller),
    offsetof(usbd_hcd_info_t, capabilities), offsetof(usbd_hcd_info_t, ndev),
    offsetof(usbd_hcd_info_t, vhcd)
};

int main(void)
{
    /* Never invoke the reachability-only helpers. */
    return 0;
}
