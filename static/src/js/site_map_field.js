/** @odoo-module **/

import { Component, onMounted, onWillUnmount, useEffect, useRef } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { loadCSS, loadJS } from "@web/core/assets";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

const DEFAULT_CENTER = [9.03, 38.74];

export class TeimSiteMapField extends Component {
    static template = "teim.SiteMapField";
    static props = { ...standardFieldProps };

    setup() {
        this.mapRef = useRef("map");
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.map = null;
        this.marker = null;
        onMounted(() => this.mountMap());
        onWillUnmount(() => this.destroyMap());
        useEffect(
            () => {
                this.syncMarker();
            },
            () => [
                this.props.record.data.site_latitude,
                this.props.record.data.site_longitude,
            ]
        );
    }

    async mountMap() {
        await loadJS("/web_map/static/lib/leaflet/leaflet.js");
        await loadCSS("/web_map/static/lib/leaflet/leaflet.css");
        if (!this.mapRef.el || this.map) {
            return;
        }
        const latitude = this.props.record.data.site_latitude || DEFAULT_CENTER[0];
        const longitude = this.props.record.data.site_longitude || DEFAULT_CENTER[1];
        this.map = L.map(this.mapRef.el).setView([latitude, longitude], this.hasPoint() ? 15 : 12);
        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
            attribution: "© OpenStreetMap",
            maxZoom: 19,
        }).addTo(this.map);
        if (!this.props.readonly) {
            this.map.on("click", (event) => this.onMapClick(event));
        }
        this.syncMarker();
        setTimeout(() => this.map && this.map.invalidateSize(), 150);
    }

    destroyMap() {
        if (this.map) {
            this.map.remove();
            this.map = null;
            this.marker = null;
        }
    }

    hasPoint() {
        return Boolean(this.props.record.data.site_latitude && this.props.record.data.site_longitude);
    }

    syncMarker() {
        if (!this.map) {
            return;
        }
        if (!this.hasPoint()) {
            if (this.marker) {
                this.map.removeLayer(this.marker);
                this.marker = null;
            }
            return;
        }
        const point = [this.props.record.data.site_latitude, this.props.record.data.site_longitude];
        if (this.marker) {
            this.marker.setLatLng(point);
        } else {
            this.marker = L.marker(point).addTo(this.map);
        }
        this.map.setView(point, Math.max(this.map.getZoom(), 14));
    }

    async onAddressChange(event) {
        await this.props.record.update({ [this.props.name]: event.target.value });
    }

    async locateAddress() {
        if (!this.props.record.resId) {
            this.notification.add(_t("Save the opportunity before locating the site on the map."), {
                type: "warning",
            });
            return;
        }
        await this.props.record.save();
        await this.orm.call("crm.lead", "action_locate_site_address", [[this.props.record.resId]]);
        await this.props.record.load();
        this.syncMarker();
    }

    async onMapClick(event) {
        if (!this.props.record.resId) {
            this.notification.add(_t("Save the opportunity before identifying the site on the map."), {
                type: "warning",
            });
            return;
        }
        const result = await this.orm.call("crm.lead", "action_set_site_from_map", [
            [this.props.record.resId],
            event.latlng.lat,
            event.latlng.lng,
        ]);
        await this.props.record.update({
            site_address: result.site_address,
            site_latitude: result.site_latitude,
            site_longitude: result.site_longitude,
        });
        this.syncMarker();
    }
}

export const teimSiteMapField = {
    component: TeimSiteMapField,
    supportedTypes: ["char"],
};

registry.category("fields").add("teim_site_map", teimSiteMapField);
