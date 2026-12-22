%% beam_deflection_study.m
% Cantilever Euler-Bernoulli bending deflection & Factor of Safety (FOS)
% for a UAV brushless motor mount under Z-axis bending and 68 C motor soak.

clear; clc; close all;

csvPath = fullfile('..', 'data', 'materials.csv');
if ~isfile(csvPath)
    csvPath = fullfile('data', 'materials.csv');
end
T = readtable(csvPath, 'TextType', 'string');
rigid = T(T.family ~= "Elastomer", :);

% Motor mount equivalent cantilever geometry
L = 52;          % mm
b = 22;          % mm
t = 8;           % mm
F = 36;          % N peak load (thrust + gust)
T_op = 68;       % deg C motor housing heat soak
I = b * t^3 / 12;

n = height(rigid);
defl_mm = zeros(n, 1);
fos     = zeros(n, 1);
therm_f = zeros(n, 1);

for i = 1:n
    t_onset = max(25, 0.70 * rigid.hdt_180_c(i));
    t_ref   = max(t_onset + 8, rigid.hdt_045_c(i));
    if T_op <= t_onset
        tf = 1.0;
    elseif T_op >= t_ref
        tf = 0.25;
    else
        u = (T_op - t_onset) / (t_ref - t_onset);
        tf = max(0.25, 1.0 - 0.75 * (3*u^2 - 2*u^3));
    end
    therm_f(i) = tf;

    wet_e = 1 - rigid.wet_modulus_loss_pct(i) / 100;
    wet_s = 1 - rigid.wet_strength_loss_pct(i) / 100;
    E_eff = rigid.youngs_modulus_z_mpa(i) * wet_e * tf;
    S_eff = rigid.flex_strength_z_mpa(i) * wet_s * tf;

    sigma = (F * L) * (t / 2) / I;
    defl_mm(i) = (F * L^3) / (3 * E_eff * I);
    fos(i) = S_eff / sigma;
end

summaryTbl = table(rigid.brand, rigid.name, rigid.process, round(therm_f, 3), ...
    round(defl_mm, 3), round(fos, 2), ...
    'VariableNames', {'Brand', 'Material', 'Process', 'ThermalFactor', 'Deflection_mm', 'FOS_Z'});
disp(sortrows(summaryTbl, 'FOS_Z', 'descend'));

figure('Color', '#0c1118', 'Name', 'Motor Mount Deflection & FOS');
subplot(1, 2, 1);
barh(defl_mm);
set(gca, 'YTick', 1:n, 'YTickLabel', rigid.name, 'Color', '#121a24', 'XColor', '#e8eef5', 'YColor', '#e8eef5');
xline(0.45, '--r', '0.45 mm limit');
xlabel('Tip Deflection (mm)', 'Color', '#e8eef5');
title('Tip Deflection @ 36 N, 68 °C (Wet)', 'Color', '#e8eef5');
grid on;

subplot(1, 2, 2);
barh(fos);
set(gca, 'YTick', 1:n, 'YTickLabel', rigid.name, 'Color', '#121a24', 'XColor', '#e8eef5', 'YColor', '#e8eef5');
xline(2.5, '--r', 'FOS 2.5');
xlabel('Bending Factor of Safety (Z-axis)', 'Color', '#e8eef5');
title('Motor Mount FOS (Z-axis)', 'Color', '#e8eef5');
grid on;
