%% monte_carlo_uav.m
% Stochastic Monte Carlo reliability simulation comparing Bambu PA6-CF (wet vs dry),
% Bambu PPA-CF, Bambu PET-CF, and Formlabs Rigid 10K on the UAV motor mount.

clear; clc; close all;
rng(42);

N = 10000;
L = 52; b = 22; t = 8; I = b * t^3 / 12;
reqFOS = 2.5;

% {Label, E_z_MPa, Sf_z_MPa, proc_CV, wet_loss_E, wet_loss_S, color}
specs = {
    'Bambu PA6-CF (Drybox)',  2170, 80, 0.10, 0.00, 0.00, [0.22 0.74 0.97];
    'Bambu PA6-CF (PH 75%)',  2170, 80, 0.10, 0.348, 0.371, [0.96 0.62 0.04];
    'Bambu PET-CF',           2160, 58, 0.10, 0.015, 0.025, [0.06 0.73 0.51];
    'Bambu PPA-CF',           3200, 74, 0.10, 0.024, 0.029, [0.52 0.80 0.09];
    'Formlabs Rigid 10K',     9600, 118, 0.045, 0.010, 0.015, [0.94 0.27 0.27];
};

F = max(18, 36 + 2.88 * randn(N, 1)); % 8% gust CV

figure('Color', '#0c1118', 'Name', 'Monte Carlo Motor Mount FOS');
hold on; grid on;
set(gca, 'Color', '#121a24', 'XColor', '#e8eef5', 'YColor', '#e8eef5');

fprintf('=== Monte Carlo Reliability (N = %d, Req FOS >= %.1f) ===\n', N, reqFOS);
for k = 1:size(specs, 1)
    lbl = specs{k, 1};
    s_nom = specs{k, 3};
    cv = specs{k, 4};
    wet_s = 1 - specs{k, 6};
    s_samp = max(0.3*s_nom, s_nom * wet_s * (1 + hypot(0.055, cv) * randn(N, 1)));
    sigma = (F * L) * (t / 2) / I;
    fos = s_samp ./ sigma;
    p_pass = mean(fos >= reqFOS) * 100;
    fprintf('%-24s | Median FOS = %.2f | P05 = %.2f | P(pass) = %.1f%%\n', ...
        lbl, median(fos), prctile(fos, 5), p_pass);

    histogram(fos, 55, 'Normalization', 'pdf', 'DisplayStyle', 'stairs', ...
        'EdgeColor', specs{k, 7}, 'LineWidth', 1.8, 'DisplayName', sprintf('%s (%.1f%%)', lbl, p_pass));
end

xline(reqFOS, '--w', 'Required FOS = 2.5', 'LineWidth', 1.4);
xlabel('Factor of Safety (Z-Axis Bending)', 'Color', '#e8eef5');
ylabel('Probability Density', 'Color', '#e8eef5');
title('Monte Carlo FOS Distribution: PH Tropical Humidity Impact on PA6-CF', 'Color', '#e8eef5');
legend('TextColor', '#e8eef5', 'Color', '#0f1720', 'Location', 'northeast');
